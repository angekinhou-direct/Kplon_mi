#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Modèles pydantic des routes ajoutées pour le frontend (api/extra_router.py)."""

from pydantic import BaseModel, Field
from kplonmi.managers.models import AcountType, UsagePlan


class UpdateProfileData(BaseModel):
    """Mise à jour partielle du profil : seuls les champs envoyés sont modifiés."""
    username: str | None = Field(default=None, min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.\-]+$")
    nom: str | None = Field(default=None, min_length=1, max_length=80)
    prenom: str | None = Field(default=None, min_length=1, max_length=80)
    email: str | None = Field(default=None, max_length=120)
    telephone: str | None = Field(default=None, max_length=30)
    filiere: str | None = Field(default=None, min_length=1, max_length=120)
    plan: UsagePlan | None = None
    profile_path: str | None = Field(default=None, max_length=200)   # nom renvoyé par /auth/uploads/profile_img


class ChangePasswordData(BaseModel):
    old_password: str
    new_password: str


class SearchUsersData(BaseModel):
    q: str = Field(min_length=2, max_length=60)
    acount_type: AcountType | None = None
    limit: int = Field(default=20, ge=1, le=50)


class UsersByIdsData(BaseModel):
    ids: list[int] = Field(max_length=200)


class GroupDetailData(BaseModel):
    group_id: int
