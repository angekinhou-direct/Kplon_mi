#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utilisateur courant, déduit du TOKEN (jamais du corps de la requête).

    me: KplonmiUser = Depends(get_current_user)

Le token contient le username (unique) ; on retrouve l'utilisateur en base à chaque requête.
Un compte supprimé (anonymisé) est introuvable : son ancien token est donc refusé (401).
"""

from fastapi import Depends, Header, HTTPException, Request
from kplonmi.api.state import get_db_manager, get_auth_depends
from kplonmi.managers.models import KplonmiUser


def _username_from_token(request: Request, authorization: str = Header(...)) -> str:
    # Paresseux : la clé n'est lue qu'au premier appel, pas à l'import du module
    return get_auth_depends().verify_token(request, authorization)


async def get_current_user(username: str = Depends(_username_from_token)) -> KplonmiUser:
    db_m = await get_db_manager()
    users = await db_m.list_user(username=username, limit=1)
    if not users:
        raise HTTPException(status_code=401, detail="Compte introuvable ou supprimé.")
    return users[0]
