#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Limiteur de débit.

Deux limiteurs existent ; `limiter` (utilisé partout) pointe sur l'un des deux.
Pour revenir à l'ancien comportement (par IP), changer UNE seule ligne tout en bas :
    limiter = ip_limiter

  - ip_limiter   : une limite par adresse IP (l'ancien). Défaut : toute une salle de cours (même wifi)
                   partage la même limite.
  - user_limiter : une limite par UTILISATEUR connecté (identifié par son token JWT, signature vérifiée).
                   Sans token valide (connexion, inscription, avatar...), retombe sur l'IP.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address


def user_or_ip_key(request) -> str:
    """Clé de limitation : `user:<username>` si le token est valide, sinon `ip:<adresse>`.

    La signature est vérifiée (un token falsifié ne peut pas contourner la limite en changeant de nom) ;
    l'expiration est ignorée ici : un token expiré qui se rafraîchit garde la même clé.
    """
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            from jose import jwt
            from kplonmi.api._state import ADMIN_JWT_KEYS      # import tardif : évite toute dépendance circulaire
            claims = jwt.decode(
                auth[7:].strip(), ADMIN_JWT_KEYS, algorithms=["HS256"], options={"verify_exp": False},
            )
            if claims.get("sub"):
                return f"user:{claims['sub']}"
        except Exception:
            pass
    return f"ip:{get_remote_address(request)}"


ip_limiter = Limiter(key_func=get_remote_address)
user_limiter = Limiter(key_func=user_or_ip_key)

# >>> LE SEUL CHANGEMENT À FAIRE POUR BASCULER : ip_limiter (ancien)  <->  user_limiter (nouveau)
limiter = user_limiter
