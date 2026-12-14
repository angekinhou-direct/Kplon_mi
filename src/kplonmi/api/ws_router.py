#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 08:44:35 2026

@author: hounsousamuel
"""

"""
Router WebSocket : messagerie temps réel (texte).

Deux endpoints indépendants, car les règles diffèrent :
    /ws/conv?ticket=...   conversations 1-à-1
    /ws/group?ticket=...  groupes de mentorat ET communautés (une seule fonction,
                           seules les règles d'accès changent : voir DBManager.can_access_group)

Authentification : le client demande un TICKET (POST /ws_ticket, avec son token), puis ouvre
la WebSocket avec ce ticket (à usage unique, 30 s). Le token ne passe jamais dans l'URL.
L'en-tête Origin est aussi vérifié. `sender_id` du message doit égaler l'utilisateur du ticket.
Les fichiers passent par /uploads/conv_group_docs (HTTP), puis sont diffusés ici.

Protocole entrant (JSON) :
    {"type": "ping"}
    {"type": "message", "conversation_id": 3, "sender_id": 7, "content": "...", "client_id": "abc"}
    {"type": "message", "group_id": 2, "sender_id": 7, "content": "...", "client_id": "abc"}
Sortant : {"type": "ack"|"message"|"notification"|"error"|"pong", ...}
"""

from pydantic import ValidationError
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, WebSocketException, status
from kplonmi.api.state import get_db_manager, get_ws_manager
from kplonmi.api.models.chat_model import (
    WSConvSend, WSGroupSend, WSAckEvent, WSErrorEvent, WSPong
)
from kplonmi.managers.db_errors import DBError
import time
from collections import deque
from kplonmi.configs.config import ALLOWED_ORIGINS, WS_RATE_MAX, WS_RATE_WINDOW
from kplonmi.api.ws_manager import deliver_conv_message, deliver_group_message, CHANNELS

router = APIRouter()


async def _send_error(ws: WebSocket, code: str, message: str) -> None:
    try:
        await ws.send_json(WSErrorEvent(code=code, message=message).model_dump(mode="json"))
    except Exception:
        pass


async def _handle_conv(ws, db_m, wsm, user_id: int, data: WSConvSend) -> None:
    msg = await db_m.send_conversation_message(data.conversation_id, user_id, data.content)
    conv = (await db_m.list_conversation(ids=[data.conversation_id], limit=1))[0]
    await ws.send_json(WSAckEvent(
        client_id=data.client_id, message_id=msg.id, created_at=msg.created_at.isoformat(),
    ).model_dump(mode="json"))
    await deliver_conv_message(wsm, conv, msg, exclude_ws=ws)


async def _handle_group(ws, db_m, wsm, user_id: int, data: WSGroupSend) -> None:
    msg = await db_m.send_group_message(data.group_id, user_id, data.content)
    group = (await db_m.list_groups(ids=[data.group_id], limit=1))[0]
    await ws.send_json(WSAckEvent(
        client_id=data.client_id, message_id=msg.id, created_at=msg.created_at.isoformat(),
    ).model_dump(mode="json"))
    await deliver_group_message(db_m, wsm, group, msg, exclude_ws=ws)


async def _serve(ws: WebSocket, ticket: str, channel: str, model, handler) -> None:
    """Boucle commune aux deux endpoints. L'identité vient du ticket (délivré par POST /ws_ticket)."""
    db_m = await get_db_manager()
    wsm = get_ws_manager()
    registered = False
    rejected = False       # True si une WebSocketException va fermer la connexion (Starlette s'en charge)
    try:
        if channel not in CHANNELS:
            raise WebSocketException(
                code=status.WS_1008_POLICY_VIOLATION, reason="CHANNEL_NOT_FOUND"
            )
            
        # Les WebSockets ne sont PAS protégées par CORS : on vérifie l'origine nous-mêmes
        origin = ws.headers.get("origin")
        if origin and "*" not in ALLOWED_ORIGINS and origin not in ALLOWED_ORIGINS:
            raise WebSocketException(
                code=status.WS_1008_POLICY_VIOLATION, reason="ORIGIN_NOT_ALLOWED"
            )
        user_id = wsm.consume_ticket(ticket)
        if user_id is None:
            raise WebSocketException(
                code=status.WS_1008_POLICY_VIOLATION, reason="INVALID_TICKET"
            )
        if not await db_m.list_user(id=user_id, limit=1):
            raise WebSocketException(
                code=status.WS_1008_POLICY_VIOLATION, reason="USER_NOT_FOUND"
            )
        await ws.accept()
        wsm.connect(channel, user_id, ws)
        registered = True
        recent: deque = deque()        # horodatages des derniers messages de CETTE connexion

        while True:
            try:
                raw = await ws.receive_json()
            except WebSocketDisconnect:
                raise
            except Exception:
                await _send_error(ws, "INVALID_JSON", "Le message doit être du JSON valide.")
                raise WebSocketException(
                    code=status.WS_1008_POLICY_VIOLATION, reason="INVALID_DATA_STRUCTURE"
                )

            if isinstance(raw, dict) and raw.get("type") == "ping":
                await ws.send_json(WSPong().model_dump(mode="json"))
                continue

            try:
                data = model.model_validate(raw)
            except ValidationError:
                await _send_error(ws, "INVALID_DATA_STRUCTURE", "Structure de données invalide.")
                raise WebSocketException(
                    code=status.WS_1008_POLICY_VIOLATION, reason="INVALID_DATA_STRUCTURE"
                )

            now = time.monotonic()
            while recent and now - recent[0] > WS_RATE_WINDOW:
                recent.popleft()
            if len(recent) >= WS_RATE_MAX:
                await _send_error(ws, "RATE_LIMITED", "Trop de messages envoyés d'un coup : patientez quelques secondes.")
                continue
            recent.append(now)

            if data.sender_id != user_id:
                await _send_error(ws, "SENDER_MISMATCH", "sender_id ne correspond pas à la connexion.")
                raise WebSocketException(
                    code=status.WS_1008_POLICY_VIOLATION, reason="SENDER_MISMATCH"
                )

            try:
                await handler(ws, db_m, wsm, user_id, data)
            except DBError as e:
                # Erreur « métier » (accès refusé, message vide, ...) : on informe, on reste connecté
                await _send_error(ws, e.code, e.user_message)

    except WebSocketDisconnect:
        pass

    except WebSocketException:
        rejected = True
        raise

    except Exception as e:
        print(f"Erreur WS inattendue: {type(e).__name__}: {e}")

    finally:
        if registered:
            wsm.disconnect(channel, user_id, ws)
        if not rejected:
            try:
                await ws.close()
            except Exception:
                pass


@router.websocket("/conv")
async def ws_conv(ws: WebSocket, ticket: str):
    """Messagerie des conversations 1-à-1."""
    await _serve(ws, ticket, "conv", WSConvSend, _handle_conv)


@router.websocket("/group")
async def ws_group(ws: WebSocket, ticket: str):
    """Messagerie des groupes de mentorat et des communautés."""
    await _serve(ws, ticket, "group", WSGroupSend, _handle_group)
