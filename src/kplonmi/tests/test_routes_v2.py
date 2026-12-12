#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests REST : identité = token (simulée par `as_user`), droits, erreurs nommées -> HTTP,
conversations, groupes (créer / rejoindre / renommer / quitter / supprimer), questionnaires anonymes.

Lance :  pytest test_routes_v2.py -v
"""

import os
import json
from kplonmi.configs.config import MIN_RESPONSES_FOR_RESULTS, MAX_GROUP, CONV_GROUP_DIR, PUBLIC_DIR
from kplonmi.managers.models import MessageSource

QUESTIONNAIRE = {"items": [
    {"id": "note", "text": "Satisfaction globale ?", "kind": "rating"},
    {"id": "dispo", "text": "Le mentor répond vite ?", "kind": "choice", "choices": ["oui", "non"]},
    {"id": "avis", "text": "Un commentaire ?", "kind": "text", "required": False},
]}


class TestErrorMapping:

    async def test_not_found_404(self, client, mk_user, as_user):
        admin = await mk_user("admin")
        as_user(admin)
        r = client.post("/conv/leave", json={"conv_id": 987654})
        assert r.status_code == 404 and r.json()["detail"]["code"] == "ConversationNotFoundError"

    async def test_validation_422(self, client, mk_user, as_user):
        u = await mk_user()
        as_user(u)
        r = client.post("/conv/create", json={"receiver_id": u.id})          # avec soi-même
        assert r.status_code == 422 and r.json()["detail"]["code"] == "InvalidConversationError"

    async def test_new_errors_to_http(self):
        from kplonmi.managers.db_errors import InvalidReferenceError, ObjectInUseError
        from kplonmi.utils.http_errors import db_error_to_http
        assert db_error_to_http(InvalidReferenceError()).status_code == 422
        assert db_error_to_http(ObjectInUseError()).status_code == 409


class TestGroupRights:
    """Seul l'admin crée / administre les groupes ; chacun rejoint pour soi-même."""

    async def test_only_admin_creates_and_administers(self, client, mk_user, as_user):
        admin, user, other = await mk_user("admin"), await mk_user("mentore"), await mk_user("mentore")
        as_user(user)
        for path, body in (
            ("/group/create", {"name": "X"}),
            ("/group/add_users", {"group_id": 1, "user_ids": [user.id]}),
            ("/group/remove_users", {"group_id": 1, "user_ids": [user.id]}),
            ("/group/move_user", {"user_id": user.id, "from_id": 1, "to_id": 2}),
            ("/group/add_mentor", {"group_id": 1, "mentor_id": user.id}),
            ("/conv/list", {}),
        ):
            r = client.post(path, json=body)
            assert r.status_code == 403 and r.json()["detail"]["code"] == "AdminOnlyError", path
        as_user(admin)
        assert client.post("/group/create", json={"name": "Admin"}).json()["success"]

    async def test_join_bachelor_and_mentor(self, client, mk_user, as_user):
        admin, student, mentor, mentor2 = (await mk_user("admin"), await mk_user("mentore"),
                                           await mk_user("mentor"), await mk_user("mentor"))
        as_user(admin)
        g = client.post("/group/create", json={"name": "Join"}).json()["data"]
        as_user(student)
        r = client.post("/group/join", json={"group_id": g["id"]}).json()
        assert r["success"] and student.id in r["data"]["mentores_ids"]
        as_user(mentor)
        r = client.post("/group/join", json={"group_id": g["id"]}).json()
        assert r["data"]["mentor_id"] == mentor.id
        as_user(mentor2)                                         # déjà un mentor
        r = client.post("/group/join", json={"group_id": g["id"]})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "StateConflictError"
        as_user(admin)
        assert client.post("/group/join", json={"group_id": g["id"]}).status_code == 403
        as_user(student)
        assert client.post("/group/join", json={"group_id": 987654}).status_code == 404

    async def test_group_full_and_mentor_limit(self, client, mk_user, as_user):
        admin, mentor = await mk_user("admin"), await mk_user("mentor")
        as_user(admin)
        g1 = client.post("/group/create", json={"name": "A"}).json()["data"]
        g2 = client.post("/group/create", json={"name": "B"}).json()["data"]
        users = [await mk_user("mentore") for _ in range(MAX_GROUP + 1)]
        for u in users[:MAX_GROUP]:
            as_user(u)
            assert client.post("/group/join", json={"group_id": g1["id"]}).status_code == 200
        as_user(users[MAX_GROUP])
        r = client.post("/group/join", json={"group_id": g1["id"]})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "GroupFullError"
        as_user(mentor)
        assert client.post("/group/join", json={"group_id": g2["id"]}).status_code == 200
        r = client.post("/group/join", json={"group_id": g1["id"]})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "MentorGroupLimitError"

    async def test_rename_rights_and_validation(self, client, mk_user, as_user):
        admin, mentor, student = await mk_user("admin"), await mk_user("mentor"), await mk_user("mentore")
        as_user(admin)
        g = client.post("/group/create", json={"name": "Ancien"}).json()["data"]
        as_user(mentor)
        client.post("/group/join", json={"group_id": g["id"]})
        assert client.post("/group/rename", json={"group_id": g["id"], "name": "  Les  Matheux "}).json()["data"]["name"] == "Les Matheux"
        as_user(student)
        r = client.post("/group/rename", json={"group_id": g["id"], "name": "Piraté"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "GroupManagerOnlyError"
        as_user(admin)
        assert client.post("/group/rename", json={"group_id": g["id"], "name": "Admin"}).status_code == 200
        for bad in ("   ", "x" * 200):
            r = client.post("/group/rename", json={"group_id": g["id"], "name": bad})
            assert r.status_code == 422 and r.json()["detail"]["code"] == "InvalidGroupError"

    async def test_leave_and_delete_group(self, client, mk_user, as_user):
        admin, m1 = await mk_user("admin"), await mk_user("mentore")
        as_user(admin)
        g = client.post("/group/create", json={"name": "L", "mentores_id": [m1.id]}).json()["data"]
        as_user(m1)
        assert client.post("/group/leave", json={"group_id": g["id"]}).json()["success"]
        r = client.post("/group/leave", json={"group_id": g["id"]})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "NotInGroupError"
        r = client.post("/group/delete", json={"group_id": g["id"]})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "AdminOnlyError"
        as_user(admin)
        assert client.post("/group/delete", json={"group_id": g["id"]}).json()["success"]
        assert client.post("/group/get", json={"group_id": g["id"]}).status_code == 404

    async def test_mentor_welcome_posted_once(self, client, mk_user, as_user):
        admin, mentor, m1 = await mk_user("admin"), await mk_user("mentor"), await mk_user("mentore")
        as_user(admin)
        g = client.post("/group/create", json={"name": "Accueil", "mentores_id": [m1.id]}).json()["data"]
        for _ in range(2):                                          # 2e appel = idempotent
            assert client.post("/group/add_mentor", json={"group_id": g["id"], "mentor_id": mentor.id}).json()["success"]
        msgs = client.post("/message/list", json={"group_id": g["id"]}).json()["data"]
        assert sum(1 for m in msgs if m["sender_id"] is None) == 1


class TestConversationsAndMessages:

    async def test_create_list_and_reuse(self, client, mk_user, as_user):
        a, b, c = await mk_user(), await mk_user(), await mk_user()
        as_user(a)
        first = client.post("/conv/create", json={"receiver_id": b.id}).json()
        assert first["success"] and first["data"]["sender_id"] == a.id          # l'expéditeur = token
        as_user(c)
        r2 = client.post("/conv/create", json={"receiver_id": a.id}).json()
        as_user(b)
        again = client.post("/conv/create", json={"receiver_id": a.id}).json()
        assert again["data"]["id"] == first["data"]["id"] and again["message"] == "Conversation existante."
        as_user(a)
        body = client.post("/conv/list_user", json={}).json()
        assert {d["peer_id"] for d in body["data"]} == {b.id, c.id}
        assert {d["id"] for d in body["data"]} == {first["data"]["id"], r2["data"]["id"]}

    async def test_reading_messages_requires_membership(self, client, manager, mk_user, as_user):
        a, b, outsider, admin = await mk_user(), await mk_user(), await mk_user(), await mk_user("admin")
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        msg = await manager.send_conversation_message(conv.id, a.id, "secret")
        as_user(outsider)
        for path, body in (("/message/list", {"conversation_id": conv.id}), ("/message/get", {"message_id": msg.id}),
                           ("/conv/get", {"conv_id": conv.id}), ("/message/list", {})):
            assert client.post(path, json=body).status_code == 403, path
        as_user(b)
        assert client.post("/message/list", json={"conversation_id": conv.id}).json()["data"][0]["content"] == "secret"
        as_user(admin)
        assert client.post("/message/get", json={"message_id": msg.id}).status_code == 403

    async def test_after_id_catch_up(self, client, manager, mk_user, as_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        ids = [(await manager.send_conversation_message(conv.id, a.id, t)).id for t in ("un", "deux", "trois")]
        as_user(b)
        body = client.post("/message/list", json={"conversation_id": conv.id, "after_id": ids[0]}).json()
        assert [m["content"] for m in body["data"]] == ["deux", "trois"]

    async def test_conv_leave_purges_and_removes_files(self, client, manager, mk_user, as_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        fname, path = "route_test_file.txt", os.path.join(CONV_GROUP_DIR, "route_test_file.txt")
        open(path, "w").write("x")
        await manager.create_message(content="", source=MessageSource.USER, conversation_id=conv.id,
                                     sender_id=a.id, is_file=True, path=fname)
        as_user(a)
        assert client.post("/conv/leave", json={"conv_id": conv.id}).json()["data"]["purged"] is False
        as_user(b)
        assert client.post("/conv/leave", json={"conv_id": conv.id}).json()["data"]["purged"] is True
        assert not os.path.exists(path)
        assert client.post("/conv/leave", json={"conv_id": conv.id}).status_code == 404

    async def test_cannot_act_for_someone_else(self, client, manager, mk_user, as_user):
        a, b, intruder = await mk_user(), await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        as_user(intruder)
        r = client.post("/conv/leave", json={"conv_id": conv.id, "user_id": a.id})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "NotInConversationError"

    async def test_privacy_of_user_profiles(self, client, mk_user, as_user):
        a, b, admin = await mk_user(), await mk_user(), await mk_user("admin")
        as_user(a)
        other = client.post("/user/get", json={"user_id": b.id}).json()["data"]
        assert "email" not in other and "telephone" not in other and other["username"] == b.username
        assert "email" in client.post("/user/get", json={"user_id": a.id}).json()["data"]       # le sien
        as_user(admin)
        assert "email" in client.post("/user/get", json={"user_id": b.id}).json()["data"]


class TestHubAndAccounts:

    async def test_hub_create_and_delete_rights(self, client, mk_user, as_user):
        owner, other = await mk_user(), await mk_user()      # hub public : ouvert à tout connecté
        fname, path = "route_hub_file.txt", os.path.join(PUBLIC_DIR, "route_hub_file.txt")
        open(path, "w").write("x")
        as_user(owner)
        doc = client.post("/hub/create", json={"path": fname, "source": "public"}).json()["data"]
        assert doc["sender_id"] == owner.id
        as_user(other)
        r = client.post("/hub/delete", json={"hub_id": doc["id"]})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "NotOwnerError"
        as_user(owner)
        assert client.post("/hub/delete", json={"hub_id": doc["id"]}).json()["success"]
        assert not os.path.exists(path)

    async def test_user_delete(self, client, mk_user, as_user):
        admin, u, other = await mk_user("admin"), await mk_user("mentore"), await mk_user("mentore")
        as_user(other)
        assert client.post("/user/delete", json={"user_id": u.id}).status_code == 403
        as_user(u)
        assert client.post("/user/delete", json={}).json()["success"]
        as_user(admin)
        assert client.post("/user/get", json={"user_id": u.id}).status_code == 404
        r = client.post("/user/delete", json={})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "AdminProtectedError"


class TestRealTokenDependency:
    """Sans surcharge : la vraie dépendance (token -> username -> utilisateur)."""

    def _token(self, username):
        from kplonmi.api.state import get_auth_depends
        from kplonmi.utils.jwt_utils import create_token
        return create_token(data={"username": username}, key=get_auth_depends().key, exp=600, not_before=0)

    async def test_valid_token_acts_as_that_user(self, client, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        r = client.post("/conv/leave", json={"conv_id": conv.id}, headers={"Authorization": f"Bearer {self._token(a.username)}"})
        assert r.status_code == 200
        assert (await manager.list_conversation(ids=[conv.id]))[0].sender_left is True

    async def test_missing_or_bad_token_refused(self, client):
        assert client.post("/conv/leave", json={"conv_id": 1}).status_code in (401, 422)
        r = client.post("/conv/leave", json={"conv_id": 1}, headers={"Authorization": "Bearer nimportequoi"})
        assert r.status_code in (401, 403)

    async def test_deleted_account_token_is_refused(self, client, manager, mk_user):
        u = await mk_user("mentore")
        token = self._token(u.username)
        await manager.delete_account(u.id, u.id)
        r = client.post("/conv/leave", json={"conv_id": 1}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401


class TestQuestionnaireRoutes:

    async def _setup(self, client, mk_user, as_user, n=4):
        admin = await mk_user("admin")
        members = [await mk_user("mentore") for _ in range(n)]
        as_user(admin)
        g = client.post("/group/create", json={"name": "Sat", "mentores_id": [m.id for m in members]}).json()["data"]
        q = client.post("/question/create", json={
            "title": "Mensuel", "questionnaire": QUESTIONNAIRE, "group_id": g["id"], "period": "2026-11"}).json()["data"]
        return admin, members, g, q

    async def test_full_flow_and_aggregation(self, client, mk_user, as_user):
        admin, members, g, q = await self._setup(client, mk_user, as_user)
        assert q["owner_id"] == admin.id and q["is_open"]

        def answer(m, note, dispo, avis=None):
            as_user(m)
            answers = [{"id": "note", "value": note}, {"id": "dispo", "value": dispo}]
            if avis:
                answers.append({"id": "avis", "value": avis})
            return client.post("/response/submit", json={"question_id": q["id"], "answers": answers})

        assert answer(members[0], 5, "oui", "Super").status_code == 200
        assert answer(members[1], 3, "non").status_code == 200
        as_user(admin)
        r = client.post("/question/results", json={"question_id": q["id"]})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "NotEnoughResponsesError"
        assert answer(members[2], 4, "oui").status_code == 200
        as_user(admin)
        res = client.post("/question/results", json={"question_id": q["id"]}).json()["data"]
        assert res["n_responses"] == MIN_RESPONSES_FOR_RESULTS
        note = next(i for i in res["items"] if i["id"] == "note")
        assert note["average"] == 4.0
        assert next(i for i in res["items"] if i["id"] == "avis")["comments"] == ["Super"]
        as_user(members[0])
        assert client.post("/question/has_responded", json={"question_id": q["id"]}).json()["data"]["has_responded"] is True
        as_user(members[3])
        assert client.post("/question/has_responded", json={"question_id": q["id"]}).json()["data"]["has_responded"] is False

    async def test_response_errors(self, client, mk_user, as_user):
        admin, members, g, q = await self._setup(client, mk_user, as_user, n=2)
        ok = {"question_id": q["id"], "answers": [{"id": "note", "value": 4}, {"id": "dispo", "value": "oui"}]}
        as_user(members[0])
        assert client.post("/response/submit", json=ok).status_code == 200
        r = client.post("/response/submit", json=ok)
        assert r.status_code == 409 and r.json()["detail"]["code"] == "AlreadyRespondedError"
        as_user(members[1])
        bad = {**ok, "answers": [{"id": "note", "value": 9}, {"id": "dispo", "value": "oui"}]}
        r = client.post("/response/submit", json=bad)
        assert r.status_code == 422 and r.json()["detail"]["code"] == "InvalidResponseError"
        as_user(await mk_user("mentore"))
        r = client.post("/response/submit", json=ok)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "NotInGroupError"

    async def test_rights_on_questionnaires(self, client, mk_user, as_user):
        admin, members, g, q = await self._setup(client, mk_user, as_user, n=2)
        student, other_mentor, mentor = members[0], await mk_user("mentor"), await mk_user("mentor")
        body = {"questionnaire": QUESTIONNAIRE, "group_id": g["id"]}
        as_user(student)
        assert client.post("/question/create", json=body).status_code == 403          # un bachelier ne crée pas
        as_user(other_mentor)
        assert client.post("/question/create", json=body).status_code == 403          # pas le mentor de ce groupe
        as_user(admin)
        client.post("/group/add_mentor", json={"group_id": g["id"], "mentor_id": mentor.id})
        as_user(mentor)
        assert client.post("/question/create", json=body).status_code == 200          # mentor de SON groupe
        assert client.post("/question/create", json={"questionnaire": QUESTIONNAIRE}).status_code == 403   # sans groupe
        for path in ("/question/close", "/question/delete", "/question/results"):
            as_user(student)
            assert client.post(path, json={"question_id": q["id"]}).status_code == 403, path
        as_user(admin)
        assert client.post("/question/close", json={"question_id": q["id"]}).json()["success"]
        assert client.post("/question/delete", json={"question_id": q["id"]}).json()["success"]
        assert client.post("/question/get", json={"question_id": q["id"]}).status_code == 404
