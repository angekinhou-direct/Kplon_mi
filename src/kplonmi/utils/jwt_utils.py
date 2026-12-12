#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 07:27:49 2026

@author: hounsousamuel
"""
import time
from jose import jwt
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, status
from kplonmi.configs.config import (
    DEFAULT_REFRESH_GRACE_SECONDS, DEFAULT_MAX_SESSION_SECONDS
)   

def create_token(
    data: dict, key: bytes | str, exp: int, 
    not_before: int, algorithm: str = jwt.ALGORITHMS.HS256, auth_time: int | None = None
):
    try:
        iat = datetime.now(tz=timezone.utc)
        jwt_data = {
            "sub": data["username"],
            "iat": iat,
            "exp": iat + timedelta(seconds=exp),   # CORRIGÉ : TOKEN_LIFETIME est en secondes (c'était des minutes)
            "auth_time": int(auth_time if auth_time is not None else time.time()),   # instant du VRAI login, recopié au refresh
            "nbf": iat - timedelta(seconds=not_before)
        }
        token = jwt.encode(jwt_data, key=key, algorithm=algorithm or jwt.ALGORITHMS.HS256)
        return token
    except Exception as e:
        print("Erreur dans la création du token jwt :", str(e))

def verify_token(token:str, key:bytes|str, verify_exp:bool = True, algorithm: str = None):
    try:
        decoded = jwt.decode(
            token, key, 
            algorithms=[algorithm or jwt.ALGORITHMS.HS256], 
            options={
            'verify_exp': verify_exp,
            }
        )
        return decoded["sub"]
    
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="TOKEN_EXPIRED",
            headers={"WWW-Authenticate": "Bearer"}
        )
        
    except jwt.JWTError as e:
        # print('Erreur jwt: ', type(e).__name__, ": ", str(e))
        e
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    except Exception as e:
        # print('Erreur : ', type(e).__name__, ": ", str(e))
        e
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Erreur générale !",
            headers={"WWW-Authenticate": "Bearer"}
        )
        
def verify_token_allow_expired(token: str, key: bytes | str, grace_seconds: int, algorithm: str = None):
    """Pour le REFRESH : accepte un token signé correctement et expiré depuis moins de `grace_seconds`.

    La signature est toujours vérifiée ; seule l'expiration est assouplie.
    Retourne le username (claim `sub`) ou lève HTTPException 401.
    """
    try:
        claims = jwt.decode(
            token, key, algorithms=[algorithm or jwt.ALGORITHMS.HS256],
            options={"verify_exp": False},
        )
        exp = claims.get("exp")
        if exp is None:
            raise ValueError("pas d'expiration")
        now = datetime.now(tz=timezone.utc).timestamp()
        if now > float(exp) + grace_seconds:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="TOKEN_TOO_OLD",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return claims["sub"]
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide",
            headers={"WWW-Authenticate": "Bearer"},
        )

def verify_token_for_refresh(token: str, key, grace_seconds: float = DEFAULT_REFRESH_GRACE_SECONDS,
                             max_session_seconds: float = DEFAULT_MAX_SESSION_SECONDS, algorithm: str = None) -> dict:
    """Signature valide + expiré depuis au plus `grace_seconds` + session de moins de `max_session_seconds`. Renvoie les claims."""
    try:
        claims = jwt.decode(token, key, algorithms=[algorithm or jwt.ALGORITHMS.HS256], options={"leeway": grace_seconds})
        claims["sub"]
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="TOKEN_EXPIRED",
                            headers={"WWW-Authenticate": "Bearer"})
    except (jwt.JWTError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalide",
                            headers={"WWW-Authenticate": "Bearer"})
    started = float(claims.get("auth_time", claims.get("iat", 0)))
    if time.time() - started > max_session_seconds:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="SESSION_TOO_OLD",
                            headers={"WWW-Authenticate": "Bearer"})
    return claims
    
if __name__ == "__main__":
    token = jwt.encode({'a': 'b'}, 'secret'.encode(), algorithm='HS256')
    print(token)
    data = jwt.decode(token, "secret")
    print(data)