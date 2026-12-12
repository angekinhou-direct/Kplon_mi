#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""

"""
Gestionnaire des connexions WebSocket + aides de diffusion.

Deux canaux indépendants : "conv" (conversations 1-à-1) et "group" (groupes de
mentorat et communautés). Un utilisateur peut avoir plusieurs connexions par
canal (téléphone + ordinateur) : chaque message est envoyé à toutes.
"""

import time
import secrets
from fastapi import WebSocket
from kplonmi.configs.config import WS_TICKET_TTL
from kplonmi.api.models.chat_model import (
    WSMessageEvent, WSNotificationEvent,
)
from kplonmi.managers.models import AcountType
from kplonmi.utils.models_utils import dump_message

CHANNELS = ("conv", "group")


class WSManager:
    def __init__(self):
        self._conns: dict[str, dict[int, set[WebSocket]]] = {c: {} for c in CHANNELS}
        self._tickets: dict[str, tuple[int, float]] = {}      # ticket -> (user_id, expiration)

    # -- tickets de connexion (le token ne passe jamais dans l'URL) ----------------------
    def issue_ticket(self, user_id: int, ttl: float = WS_TICKET_TTL) -> str:
        """Ticket aléatoire, à usage unique, valable `ttl` secondes : sert à ouvrir UN WebSocket."""
        now = time.monotonic()
        self._tickets = {t: v for t, v in self._tickets.items() if v[1] > now}   # purge des expirés
        ticket = secrets.token_urlsafe(24)
        self._tickets[ticket] = (user_id, now + ttl)
        return ticket

    def consume_ticket(self, ticket: str) -> int | None:
        """Retourne le user_id du ticket (et le détruit), ou None s'il est inconnu, déjà utilisé ou expiré."""
        entry = self._tickets.pop(ticket, None)
        if entry is None or entry[1] <= time.monotonic():
            return None
        return entry[0]

    # -- connexions ------------------------------------------------------------
    def connect(self, channel: str, user_id: int, ws: WebSocket) -> None:
        self._conns[channel].setdefault(user_id, set()).add(ws)

    def disconnect(self, channel: str, user_id: int, ws: WebSocket) -> None:
        socks = self._conns[channel].get(user_id)
        if not socks:
            return
        socks.discard(ws)
        if not socks:
            self._conns[channel].pop(user_id, None)

    def is_connected(self, channel: str, user_id: int) -> bool:
        return bool(self._conns[channel].get(user_id))

    def connected_ids(self, channel: str) -> set[int]:
        return set(self._conns[channel])

    # -- envoi -------------------------------------------------------------------
    async def send_to_user(
        self, channel: str, user_id: int, payload: dict, exclude_ws: WebSocket | None = None
    ) -> int:
        """Envoie à toutes les connexions de l'utilisateur. Retourne le nombre d'envois réussis."""
        sent = 0
        for ws in list(self._conns[channel].get(user_id, ())):
            if ws is exclude_ws:
                continue
            try:
                await ws.send_json(payload)
                sent += 1
            except Exception:
                self.disconnect(channel, user_id, ws)   # connexion morte : on la retire
        return sent


# =============================================================================
# Diffusion d'un message déjà enregistré en base
# =============================================================================

async def deliver_conv_message(wsm: WSManager, conv, msg, exclude_ws=None) -> None:
    payload = WSMessageEvent(channel="conv", data=dump_message(msg)).model_dump(mode="json")
    for uid in {conv.sender_id, conv.receiver_id}:
        await wsm.send_to_user("conv", uid, payload, exclude_ws=exclude_ws)


async def deliver_group_message(db_m, wsm: WSManager, group, msg, exclude_ws=None) -> None:
    payload = WSMessageEvent(channel="group", data=dump_message(msg)).model_dump(mode="json")
    if group.is_community:
        # audience ouverte : on ne parle qu'aux connectés dont le rôle donne accès
        allowed = set(await db_m.group_recipient_ids(group))
        targets = wsm.connected_ids("group") & allowed
    else:
        targets = set(db_m.group_member_ids(group))
        # L'admin supervise tous les groupes : il reçoit aussi les messages en direct
        admins = {u.id for u in await db_m.list_user(acount_type=AcountType.ADMIN, limit=None)}
        targets |= (wsm.connected_ids("group") & admins)
    for uid in targets:
        await wsm.send_to_user("group", uid, payload, exclude_ws=exclude_ws)


async def notify_mentor_joined(db_m, wsm: WSManager, group, mentor_id: int, welcome_msg=None) -> None:
    """les membres reçoivent une notification et le message d'accueil."""
    event = WSNotificationEvent(
        event="mentor_joined",
        data={"group_id": group.id, "mentor_id": mentor_id},
    ).model_dump(mode="json")
    for uid in db_m.group_member_ids(group):
        await wsm.send_to_user("group", uid, event)
    if welcome_msg is not None:
        await deliver_group_message(db_m, wsm, group, welcome_msg)
