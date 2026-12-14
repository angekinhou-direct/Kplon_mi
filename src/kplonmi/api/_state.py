#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Secrets de l'API, lus dans le .env.

CORRIGÉ (voir BACKEND_BUGS.md, bugs 1 et 2) :
  - la clé JWT venait de la mauvaise variable d'environnement (la clé ADMIN) ;
  - elle était hachée avec bcrypt, donc DIFFÉRENTE à chaque démarrage (tous les tokens
    devenaient invalides au redémarrage) : on utilise maintenant un SHA-256 stable ;
  - le mot de passe admin était comparé à un hash de 32 octets bruts, impossible à taper :
    on compare maintenant le SHA-256 (hexadécimal) du mot de passe saisi.
"""

import asyncio
import hashlib
from kplonmi.utils.crypto_utils import hashpw, checkpw
from kplonmi.utils.env_utils import getenv_required

ADMIN_SECRET_KEY_ENV = "KPLONMI_ADMIN_SECRET_KEY"
ADMIN_JWT_KEYS_ENV = "KPLONMI_ADMIN_JWT_KEYS_ENV"


def _sha_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


# --- Mot de passe admin ------------------------------------------------------------------
_raw_admin_secret = getenv_required(
    ADMIN_SECRET_KEY_ENV, help_text="Clé secrète admin", exit_=True
)
if len(_raw_admin_secret) < 20:
    raise RuntimeError("La clé secrète admin est trop courte")

# hashpw = bcrypt(sha256_hex(secret)) : le SHA-256 est déjà fait dans crypto_utils
ADMIN_SECRET_KEY = hashpw(_raw_admin_secret)


def check_admin_password(candidate: str | None) -> bool:
    """Vrai si `candidate` est le mot de passe admin du .env (jamais d'exception)."""
    if not candidate or not isinstance(candidate, str):
        return False
    try:
        return checkpw(candidate, ADMIN_SECRET_KEY)
    except Exception:
        return False


async def acheck_admin_password(candidate: str | None) -> bool:
    """Version asynchrone : bcrypt tourne dans un thread (ne bloque pas l'API)."""
    from kplonmi.utils.crypto_utils import _BCRYPT_POOL
    return await asyncio.get_running_loop().run_in_executor(_BCRYPT_POOL, check_admin_password, candidate)


# --- Clé de signature des tokens JWT -----------------------------------------------------
# Les tokens sont signés avec la clé JWT (variable KPLONMI_ADMIN_JWT_KEYS_ENV) ;
# SHA-256 est déterministe : la clé reste la même après un redémarrage.
_raw_jwt_key = getenv_required(
    ADMIN_JWT_KEYS_ENV, help_text="Clé token jwt", exit_=True
)
if len(_raw_jwt_key) < 20:
    raise RuntimeError("La clé token est trop courte")

ADMIN_JWT_KEYS = _sha_hex(_raw_jwt_key)
