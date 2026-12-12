#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:29:45 2026

@author: hounsousamuel
"""

from fastapi import Request, Header, HTTPException
from kplonmi.utils.jwt_utils import verify_token as _vt


class AuthDepends:
    def __init__(self, key: str | bytes, algorithm: str | None):
        self.key = key
        self.alg = algorithm
    
    def verify_token(
        self,
        request: Request,
        authorization: str = Header(...),
    ):
        try:
            scheme, token = authorization.split()
            if scheme.lower() != "bearer":
                raise HTTPException(401, "Schéma d'authentification invalide")
        except ValueError:
            raise HTTPException(401, "Format du header Authorization invalide")

        return _vt(
            token=token, 
            key=self.key,
            verify_exp=True,
            algorithm=self.alg
        )
        