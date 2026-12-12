#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 08:41:50 2026

@author: hounsousamuel
"""

import json
from sqlalchemy import inspect as sa_inspect
from kplonmi.managers.models import KplonmiUser, AcountType

# Champs qui ne sortent JAMAIS, pour aucun utilisateur
SENSITIVE_FIELDS = frozenset({
    "password_hash",
    "secret_hash", "secret_hash2",
    "secret_question", "secret_question2",
})


def dump_user(user: KplonmiUser, excludes: list | None = None) -> dict:
    """Dump d'un utilisateur sans les champs sensibles.

    - Admin   : son dump seul.
    - Mentor  : son dump + "mentores" (liste de dumps à plat).
    - Mentore : son dump + "mentor" (dump à plat, ou None).
    `excludes` s'AJOUTE aux champs sensibles, il ne peut pas les retirer.
    """
    exclude = SENSITIVE_FIELDS | set(excludes or ())

    def flat(u: KplonmiUser) -> dict:
        return u.model_dump(mode="json", exclude=exclude)

    data = flat(user)

    # Relations déjà chargées uniquement : évite un lazy-load hors session
    unloaded = sa_inspect(user).unloaded

    if user.acount_type == AcountType.MENTOR and "mentores" not in unloaded:
        data["mentores"] = [flat(m) for m in user.mentores]
    elif user.acount_type == AcountType.MENTORE and "mentor" not in unloaded:
        data["mentor"] = flat(user.mentor) if user.mentor else None

    return data

# Ce que TOUT LE MONDE peut voir d'un compte : l'anonymat passe par le username et la photo.
PUBLIC_USER_FIELDS = ("id", "username", "profile_path", "filiere", "acount_type", "created_at")


def dump_public_user(user: KplonmiUser) -> dict:
    """Profil public à plat : username, photo, filière, rôle (ni nom, ni email, ni téléphone)."""
    full = user.model_dump(mode="json", include=set(PUBLIC_USER_FIELDS))
    return {k: full.get(k) for k in PUBLIC_USER_FIELDS}


def dump_group(group) -> dict:
    if group is None:
        return None
    try:
        members = json.loads(group.mentores_id or "[]")
    except Exception:
        members = []
    return {
        "id": group.id,
        "name": group.name,
        "is_community": group.is_community,
        "community_type": group.community_type,
        "is_full": group.is_full,
        "n_member": group.n_member,
        "mentor_id": group.mentor_id,
        "mentores_ids": members,
        "created_at": group.created_at.isoformat() if group.created_at else None,
        "updated_at": group.updated_at.isoformat() if group.updated_at else None,
    }


def dump_conversation(conv) -> dict:
    if conv is None:
        return None
    return {
        "id": conv.id,
        "sender_id": conv.sender_id,
        "receiver_id": conv.receiver_id,
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }


def dump_message(msg) -> dict:
    if msg is None:
        return None
    try:
        receiver = json.loads(msg.receiver_id or "[]")
    except Exception:
        receiver = []
    return {
        "id": msg.id,
        "content": msg.content,
        "source": msg.source,
        "is_file": msg.is_file,
        "path": msg.path,
        "sender_id": msg.sender_id,
        "receiver_ids": receiver,
        "conversation_id": msg.conversation_id,
        "group_id": msg.group_id,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
        "updated_at": msg.updated_at.isoformat() if msg.updated_at else None,
    }


def dump_hub_doc(doc) -> dict:
    if doc is None:
        return None
    return {
        "id": doc.id,
        "path": doc.path,
        "source": doc.source,
        "sender_id": doc.sender_id,
        "group_id": doc.group_id,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
    }

def dump_question(q, with_content: bool = True) -> dict:
    if q is None:
        return None
    try:
        content = json.loads(q.content) if with_content else None
    except Exception:
        content = None
    return {
        "id": q.id,
        "title": q.title,
        "owner_id": q.owner_id,
        "group_id": q.group_id,
        "period": q.period,
        "is_open": q.is_open,
        "content": content,
        "created_at": q.created_at.isoformat() if q.created_at else None,
        "updated_at": q.updated_at.isoformat() if q.updated_at else None,
    }
