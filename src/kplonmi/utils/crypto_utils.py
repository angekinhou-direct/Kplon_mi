#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hachage des mots de passe et phrases secrètes : bcrypt(sha256_hex(secret)).

- Le SHA-256 (hexadécimal, 64 caractères) passe AVANT bcrypt : la limite de 72 octets
  de bcrypt ne tronque / ne refuse plus les secrets longs ou accentués.
- bcrypt est volontairement lent (CPU) : dans l'API on utilise les versions `a*`
  (`ahashpw`, `acheckpw`) qui l'exécutent dans un thread (asyncio.to_thread) pour ne pas
  bloquer la boucle d'événements. Les versions synchrones restent pour les scripts / tests.

⚠️ Les hash créés AVANT ce changement (bcrypt direct) ne sont plus valides :
   recréer la base de dev (create_admin.py + seed_demo.py --reset).
"""

import asyncio
import hashlib
from concurrent.futures import ThreadPoolExecutor

import bcrypt


def _prehash(password: str | bytes) -> bytes:
    if isinstance(password, str):
        password = password.encode()
    return hashlib.sha256(password).hexdigest().encode()


def hashpw(password: str | bytes) -> bytes:
    return bcrypt.hashpw(_prehash(password), bcrypt.gensalt())


def checkpw(password: str | bytes, hashed: str | bytes) -> bool:
    if isinstance(hashed, str):
        hashed = hashed.encode()
    try:
        return bcrypt.checkpw(_prehash(password), hashed)
    except ValueError:      # hash mal formé
        return False


# Pool DÉDIÉ à bcrypt : une rafale de connexions ne peut pas saturer le pool par défaut
# (partagé avec aiofiles, sqlite...) et bloquer le reste de l'API.
_BCRYPT_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="bcrypt")


async def ahashpw(password: str | bytes) -> bytes:
    """hashpw dans un thread (ne bloque pas la boucle asyncio)."""
    return await asyncio.get_running_loop().run_in_executor(_BCRYPT_POOL, hashpw, password)


async def acheckpw(password: str | bytes, hashed: str | bytes) -> bool:
    """checkpw dans un thread (ne bloque pas la boucle asyncio)."""
    return await asyncio.get_running_loop().run_in_executor(_BCRYPT_POOL, checkpw, password, hashed)


def checksalt(salt):
    try:
        salt = salt.encode() if isinstance(salt, str) else salt
        bcrypt.hashpw(b"password", salt)
        return True
    except Exception:
        return False
