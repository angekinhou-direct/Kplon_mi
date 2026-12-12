#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:41:38 2026

@author: hounsousamuel
"""


"""Modèles pydantic : messagerie (REST + WebSocket) et placement automatique."""

from typing import Literal
from pydantic import BaseModel, Field


# ----------------------------- REST ------------------------------------------

class ListUserConversationsData(BaseModel):
    limit: int | None = 100
    offset: int | None = 0


class RenameGroupData(BaseModel):
    group_id: int
    name: str


class JoinGroupData(BaseModel):
    group_id: int


class LeaveConversationData(BaseModel):
    conv_id: int                    # l'utilisateur est celui du token


class LeaveGroupData(BaseModel):
    group_id: int


class DeleteGroupData(BaseModel):
    group_id: int                   # admin uniquement (déduit du token)


class DeleteHubDocData(BaseModel):
    hub_id: int


class DeleteAccountData(BaseModel):
    user_id: int | None = None      # None = mon propre compte ; l'admin peut viser un autre compte


# ----------------------------- WebSocket : entrant ---------------------------

class WSPing(BaseModel):
    type: Literal["ping"]


class WSConvSend(BaseModel):
    """Envoi d'un message texte dans une conversation."""
    type: Literal["message"] = "message"
    conversation_id: int
    sender_id: int
    content: str
    client_id: str | None = Field(default=None, description="Identifiant côté client, renvoyé dans l'accusé")


class WSGroupSend(BaseModel):
    """Envoi d'un message texte dans un groupe ou une communauté."""
    type: Literal["message"] = "message"
    group_id: int
    sender_id: int
    content: str
    client_id: str | None = None


# ----------------------------- WebSocket : sortant ---------------------------

class WSEvent(BaseModel):
    type: str


class WSMessageEvent(WSEvent):
    type: Literal["message"] = "message"
    channel: Literal["conv", "group"]
    data: dict


class WSAckEvent(WSEvent):
    type: Literal["ack"] = "ack"
    client_id: str | None = None
    message_id: int
    created_at: str


class WSErrorEvent(WSEvent):
    type: Literal["error"] = "error"
    code: str
    message: str


class WSNotificationEvent(WSEvent):
    type: Literal["notification"] = "notification"
    event: str                       # ex : "mentor_joined"
    data: dict


class WSPong(WSEvent):
    type: Literal["pong"] = "pong"
