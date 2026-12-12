#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""


"""
Tests des WebSockets : /ws/conv et /ws/group.

Lance :  pytest test_ws.py -v
"""

import json
import pytest
from starlette.websockets import WebSocketDisconnect

from kplonmi.managers.models import CommunityType


def send(ws, **kw):
    ws.send_json(kw)


def expect_close(ws, code=1008):
    with pytest.raises(WebSocketDisconnect) as ei:
        ws.receive_json()
    assert ei.value.code == code


class TestConnection:

    async def test_invalid_ticket_refused(self, client):
        with pytest.raises(WebSocketDisconnect) as ei:
            with client.websocket_connect("/ws/conv?ticket=inconnu"):
                pass
        assert ei.value.code == 1008

    async def test_ticket_is_single_use(self, client, mk_user, ws_url):
        u = await mk_user()
        url = ws_url("conv", u)
        with client.websocket_connect(url) as ws:
            send(ws, type="ping")
            assert ws.receive_json()["type"] == "pong"
        with pytest.raises(WebSocketDisconnect) as ei:             # le même ticket ne sert qu'une fois
            with client.websocket_connect(url):
                pass
        assert ei.value.code == 1008

    async def test_expired_ticket_refused(self, client, mk_user):
        from kplonmi.api.state import get_ws_manager
        u = await mk_user()
        ticket = get_ws_manager().issue_ticket(u.id, ttl=-1)
        with pytest.raises(WebSocketDisconnect) as ei:
            with client.websocket_connect(f"/ws/conv?ticket={ticket}"):
                pass
        assert ei.value.code == 1008

    async def test_origin_checked_when_configured(self, client, mk_user, ws_url, monkeypatch):
        import kplonmi.api.ws_router as ws_module
        u = await mk_user()
        monkeypatch.setattr(ws_module, "ALLOWED_ORIGINS", ["https://kplonmi.example"])
        with pytest.raises(WebSocketDisconnect) as ei:             # un site tiers ne peut pas ouvrir la WebSocket
            with client.websocket_connect(ws_url("conv", u), headers={"origin": "https://evil.example"}):
                pass
        assert ei.value.code == 1008
        with client.websocket_connect(ws_url("conv", u), headers={"origin": "https://kplonmi.example"}) as ws:
            send(ws, type="ping")
            assert ws.receive_json()["type"] == "pong"

    async def test_ticket_route_gives_a_working_ticket(self, client, mk_user, as_user):
        u = await mk_user()
        as_user(u)
        data = client.post("/ws_ticket").json()["data"]
        assert data["expires_in"] > 0
        with client.websocket_connect(f"/ws/group?ticket={data['ticket']}") as ws:
            send(ws, type="ping")
            assert ws.receive_json()["type"] == "pong"

    async def test_ping_pong(self, ws_url, client, mk_user):
        u = await mk_user()
        with client.websocket_connect(ws_url("group", u)) as ws:
            send(ws, type="ping")
            assert ws.receive_json() == {"type": "pong"}


class TestConvWS:

    async def test_send_receive_and_persist(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", a)) as wa, \
                client.websocket_connect(ws_url("conv", b)) as wb:
            send(wa, type="message", conversation_id=conv.id, sender_id=a.id,
                 content="Salut B", client_id="c-1")
            ack = wa.receive_json()
            assert ack["type"] == "ack" and ack["client_id"] == "c-1" and ack["message_id"]

            got = wb.receive_json()
            assert got["type"] == "message" and got["channel"] == "conv"
            assert got["data"]["content"] == "Salut B" and got["data"]["sender_id"] == a.id
            assert got["data"]["id"] == ack["message_id"]

        msgs = await manager.list_messages(conversation_ids=[conv.id])
        assert [m.content for m in msgs] == ["Salut B"]

    async def test_second_device_of_sender_gets_the_message(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", a)) as phone, \
                client.websocket_connect(ws_url("conv", a)) as laptop:
            send(phone, type="message", conversation_id=conv.id, sender_id=a.id, content="hello")
            assert phone.receive_json()["type"] == "ack"
            assert laptop.receive_json()["data"]["content"] == "hello"

    async def test_business_errors_keep_connection(self, ws_url, client, manager, mk_user):
        a, b, outsider = await mk_user(), await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", outsider)) as ws:
            send(ws, type="message", conversation_id=conv.id, sender_id=outsider.id, content="intrus")
            err = ws.receive_json()
            assert err["type"] == "error" and err["code"] == "NotInConversationError"
            send(ws, type="message", conversation_id=999999, sender_id=outsider.id, content="x")
            assert ws.receive_json()["code"] == "ConversationNotFoundError"
            send(ws, type="message", conversation_id=conv.id, sender_id=outsider.id, content="   ")
            assert ws.receive_json()["code"] in ("InvalidMessageError", "NotInConversationError")
            send(ws, type="ping")                                  # toujours connecté
            assert ws.receive_json()["type"] == "pong"
        assert await manager.list_messages(conversation_ids=[conv.id]) == []

    async def test_empty_message_error_for_participant(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", a)) as ws:
            send(ws, type="message", conversation_id=conv.id, sender_id=a.id, content="  ")
            assert ws.receive_json()["code"] == "InvalidMessageError"

    async def test_sender_mismatch_closes(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", a)) as ws:
            send(ws, type="message", conversation_id=conv.id, sender_id=b.id, content="usurpation")
            assert ws.receive_json()["code"] == "SENDER_MISMATCH"
            expect_close(ws)
        assert await manager.list_messages(conversation_ids=[conv.id]) == []

    async def test_invalid_structure_closes(self, ws_url, client, mk_user):
        a = await mk_user()
        with client.websocket_connect(ws_url("conv", a)) as ws:
            send(ws, type="message", content="il manque des champs")
            assert ws.receive_json()["code"] == "INVALID_DATA_STRUCTURE"
            expect_close(ws)

    async def test_disconnected_receiver_message_still_saved(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", a)) as ws:
            send(ws, type="message", conversation_id=conv.id, sender_id=a.id, content="hors-ligne")
            assert ws.receive_json()["type"] == "ack"
        assert [m.content for m in await manager.list_messages(conversation_ids=[conv.id])] == ["hors-ligne"]


class TestClosedConversationWS:

    async def test_cannot_write_after_the_other_left(self, ws_url, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        await manager.leave_conversation(conv.id, a.id)
        with client.websocket_connect(ws_url("conv", b)) as ws:
            send(ws, type="message", conversation_id=conv.id, sender_id=b.id, content="tu es là ?")
            assert ws.receive_json()["code"] == "ConversationClosedError"
            send(ws, type="ping")
            assert ws.receive_json()["type"] == "pong"          # reste connecté


class TestGroupWS:

    async def test_group_members_receive(self, ws_url, client, manager, mk_user):
        mentor, m1, m2, outsider = [await mk_user(r) for r in ("mentor", "mentore", "mentore", "mentore")]
        g = await manager.create_group(
            name="WS", mentor_id=mentor.id, mentores_id=json.dumps([m1.id, m2.id]), n_member=2)
        with client.websocket_connect(ws_url("group", m1)) as w1, \
                client.websocket_connect(ws_url("group", mentor)) as wm, \
                client.websocket_connect(ws_url("group", outsider)) as wo:
            send(w1, type="message", group_id=g.id, sender_id=m1.id, content="Bonjour le groupe")
            assert w1.receive_json()["type"] == "ack"
            for w in (wm,):
                got = w.receive_json()
                assert got["channel"] == "group" and got["data"]["content"] == "Bonjour le groupe"
            # l'extérieur ne reçoit rien ; son propre envoi est refusé
            send(wo, type="message", group_id=g.id, sender_id=outsider.id, content="je tente")
            assert wo.receive_json()["code"] == "NotInGroupError"
        msgs = await manager.list_messages(group_ids=[g.id])
        assert [m.content for m in msgs] == ["Bonjour le groupe"]

    async def test_community_role_rules(self, ws_url, client, manager, mk_user):
        mentor1, mentor2, mentore = await mk_user("mentor"), await mk_user("mentor"), await mk_user("mentore")
        com = await manager.create_group(
            name="Com mentors", is_community=True, community_type=CommunityType.MENTORS)
        with client.websocket_connect(ws_url("group", mentor1)) as w1, \
                client.websocket_connect(ws_url("group", mentor2)) as w2, \
                client.websocket_connect(ws_url("group", mentore)) as w3:
            send(w1, type="message", group_id=com.id, sender_id=mentor1.id, content="astuce du jour")
            assert w1.receive_json()["type"] == "ack"
            assert w2.receive_json()["data"]["content"] == "astuce du jour"
            send(w3, type="message", group_id=com.id, sender_id=mentore.id, content="je peux ?")
            assert w3.receive_json()["code"] == "NotInGroupError"      # le bachelier n'entre pas
            send(w3, type="ping")
            assert w3.receive_json()["type"] == "pong"                  # et n'a reçu aucun message de mentors

    async def test_mentor_joined_notification_and_welcome(self, ws_url, client, manager, mk_user, as_user):
        m1, mentor = await mk_user("mentore"), await mk_user("mentor")
        g = await manager.create_group(name="Arrivee", mentores_id=json.dumps([m1.id]), n_member=1)
        with client.websocket_connect(ws_url("group", m1)) as ws:
            as_user(await mk_user("admin"))
            r = client.post("/group/add_mentor", json={"group_id": g.id, "mentor_id": mentor.id})
            assert r.status_code == 200
            first, second = ws.receive_json(), ws.receive_json()
            kinds = {first["type"], second["type"]}
            assert kinds == {"notification", "message"}
            notif = first if first["type"] == "notification" else second
            welcome = first if first["type"] == "message" else second
            assert notif["event"] == "mentor_joined" and notif["data"]["mentor_id"] == mentor.id
            assert welcome["data"]["sender_id"] is None and welcome["data"]["group_id"] == g.id

    async def test_uploaded_file_is_pushed_to_connected_receiver(self, ws_url, client, manager, mk_user, as_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with client.websocket_connect(ws_url("conv", b)) as wb:
            as_user(a)
            r = client.post(
                "/uploads/conv_group_docs",
                files=[("file", ("cours.txt", b"contenu", "text/plain"))],
                data={"json_data": json.dumps({
                    "id": conv.id, "receiver_id": [b.id], "for_group": False})},
            )
            assert r.json()["success"] is True
            got = wb.receive_json()
            assert got["type"] == "message" and got["data"]["is_file"] is True
            assert got["data"]["path"] and got["data"]["conversation_id"] == conv.id

if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))