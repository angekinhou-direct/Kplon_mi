#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inscription avec création de groupe (new_group_name) et limite de débit des inscriptions."""

import json
import pytest
from uuid import uuid4

from kplonmi.configs.config import MAX_GROUP
from kplonmi.managers.models import AcountType
from kplonmi.utils.limiter import limiter


def signup(role, new_group_name=None, group_id=None, **extra):
    tag = uuid4().hex[:8]
    body = {
        "acount_type": role, "nom": "N", "prenom": "P", "username": f"su_{tag}",
        "email": f"su_{tag}@test.com", "telephone": f"+2299{uuid4().int % 10**8:08d}",
        "filiere": "GL", "password": "pass1234", "secret": "s1", "secret2": "s2",
        "secret_question": "Q1", "secret_question2": "Q2", "plan": "free",
    }
    if new_group_name is not None:
        body["new_group_name"] = new_group_name
    if group_id is not None:
        body["group_id"] = group_id
    body.update(extra)
    return body


@pytest.fixture(autouse=True)
async def clean_groups(manager):
    """Chaque test part sans groupe de mentorat : « disponible » dépend de ce qui existe déjà."""
    for g in await manager.list_groups(limit=None, is_community=False):
        await manager.delete_group(g)


async def mentoring_groups_of(manager, user_id):
    return await manager.list_groups(user_ids=[user_id], is_community=False, limit=None)


class TestSignupCreatesGroup:

    async def test_bachelor_creates_group_and_is_first_member(self, client, manager):
        r = client.post("/auth/create_account", json=signup("mentoré", new_group_name="  Les   Premiers "))
        assert r.json()["success"] is True
        users = await manager.list_user(acount_type=AcountType.MENTORE, limit=None)
        me = users[-1]
        groups = await mentoring_groups_of(manager, me.id)
        assert len(groups) == 1
        g = groups[0]
        assert g.name == "Les Premiers" and json.loads(g.mentores_id) == [me.id]
        assert g.n_member == 1 and g.mentor_id is None and g.is_community is False

    async def test_mentor_gets_a_waiting_group(self, client, manager):
        r = client.post("/auth/create_account", json=signup("mentor", new_group_name="Groupe de Koffi"))
        assert r.json()["success"] is True
        me = (await manager.list_user(acount_type=AcountType.MENTOR, limit=None))[-1]
        g = (await mentoring_groups_of(manager, me.id))[0]
        assert g.mentor_id == me.id and g.n_member == 0 and g.name == "Groupe de Koffi"

    async def test_bachelor_can_then_join_the_mentors_waiting_group(self, client, manager, mk_user, as_user):
        r = client.post("/auth/create_account", json=signup("mentor", new_group_name="Attente"))
        assert r.json()["success"]
        mentor = (await manager.list_user(acount_type=AcountType.MENTOR, limit=None))[-1]
        g = (await mentoring_groups_of(manager, mentor.id))[0]
        student = await mk_user("mentore")
        as_user(student)
        out = client.post("/group/join", json={"group_id": g.id}).json()
        assert out["success"] and student.id in out["data"]["mentores_ids"]

    async def test_choosing_an_existing_group_creates_nothing(self, client, manager):
        g = await manager.create_group(name="Existant")
        before = len(await manager.list_groups(limit=None))
        r = client.post("/auth/create_account", json=signup("mentoré", group_id=[g.id]))
        assert r.json()["success"] is True
        assert len(await manager.list_groups(limit=None)) == before
        assert (await manager.list_groups(ids=[g.id]))[0].n_member == 1

    async def test_invalid_group_name_creates_nothing(self, client, manager):
        before_users = len(await manager.list_user(limit=None))
        for bad in ("   ", "x" * 200):
            body = signup("mentoré", new_group_name=bad)
            out = client.post("/auth/create_account", json=body).json()
            assert out["success"] is False and out["code"] == "InvalidGroupError"
            assert await manager.list_user(username=body["username"]) == []      # pas de compte à moitié créé
        assert len(await manager.list_user(limit=None)) == before_users

    async def test_signup_is_atomic_if_group_creation_fails(self, client, manager):
        """Un mentor qui a déjà atteint sa limite ne peut pas créer de groupe : pas de compte non plus."""
        full = await manager.create_group(name="Plein")
        users = [await manager.create_user(
            "mentore", nom="a", prenom="b", username=f"fill_{uuid4().hex[:6]}",
            email=f"fill_{uuid4().hex[:6]}@t.com", telephone=f"+2299{uuid4().int % 10**8:08d}",
            filiere="GL") for _ in range(MAX_GROUP)]
        await manager.add_to_group(id=full.id, user_id=[u.id for u in users])
        body = signup("mentoré", group_id=[full.id])                          # groupe plein
        out = client.post("/auth/create_account", json=body).json()
        assert out["success"] is False
        assert await manager.list_user(username=body["username"]) == []

    async def test_new_group_name_is_ignored_for_admin(self, client, manager):
        before = len(await manager.list_groups(limit=None))
        # (l'admin existe déjà en base de test : la création échoue pour une autre raison, sans groupe créé)
        client.post("/auth/create_account", json=signup("admin", new_group_name="Ne doit pas exister"))
        assert len(await manager.list_groups(limit=None)) == before


class TestClientCannotLie:
    """« Aucun groupe ne me convient » est refusé s'il existe des groupes à lui proposer."""

    async def test_bachelor_asking_new_group_while_a_group_has_room(self, client, manager):
        g = await manager.create_group(name="Ouvert")                 # un groupe avec de la place existe
        body = signup("mentoré", new_group_name="Mon groupe")
        out = client.post("/auth/create_account", json=body).json()
        assert out["success"] is False and out["code"] == "GroupsAvailable"
        assert [x["id"] for x in out["groups"]] == [g.id]             # le serveur renvoie la liste à afficher
        assert await manager.list_user(username=body["username"]) == []
        assert len(await manager.list_groups(limit=None, is_community=False)) == 1   # aucun groupe créé

    async def test_bachelor_refused_when_a_mentor_has_room(self, client, manager):
        mentor = await manager.create_user(
            "mentor", nom="a", prenom="b", username=f"m_{uuid4().hex[:6]}", email=f"m_{uuid4().hex[:6]}@t.com",
            telephone=f"+2299{uuid4().int % 10**8:08d}", filiere="GL")
        await manager.create_group(name="Avec mentor", mentor_id=mentor.id)          # un mentor a de la place
        body = signup("mentoré", new_group_name="Mon groupe")
        out = client.post("/auth/create_account", json=body).json()
        assert out["success"] is False and out["code"] == "GroupsAvailable"
        assert str(mentor.id) in {str(k) for k in out["mentors"]} and out["groups"] == []
        assert await manager.list_user(username=body["username"]) == []

    async def test_bachelor_new_group_allowed_when_all_groups_are_full(self, client, manager):
        full = await manager.create_group(name="Plein")
        users = [await manager.create_user(
            "mentore", nom="a", prenom="b", username=f"f_{uuid4().hex[:6]}", email=f"f_{uuid4().hex[:6]}@t.com",
            telephone=f"+2299{uuid4().int % 10**8:08d}", filiere="GL") for _ in range(MAX_GROUP)]
        await manager.add_to_group(id=full.id, user_id=[u.id for u in users])
        out = client.post("/auth/create_account", json=signup("mentoré", new_group_name="Nouveau")).json()
        assert out["success"] is True

    async def test_mentor_only_cares_about_groups_without_mentor(self, client, manager):
        mentor = await manager.create_user(
            "mentor", nom="a", prenom="b", username=f"m_{uuid4().hex[:6]}", email=f"m_{uuid4().hex[:6]}@t.com",
            telephone=f"+2299{uuid4().int % 10**8:08d}", filiere="GL")
        await manager.create_group(name="Déjà un mentor", mentor_id=mentor.id)    # pas disponible pour un mentor
        out = client.post("/auth/create_account", json=signup("mentor", new_group_name="Le mien")).json()
        assert out["success"] is True
        orphan = await manager.create_group(name="Sans mentor")                   # disponible : il doit le choisir
        out = client.post("/auth/create_account", json=signup("mentor", new_group_name="Encore un")).json()
        assert out["success"] is False and [g["id"] for g in out["groups"]] == [orphan.id]

    async def test_choosing_a_group_is_never_blocked(self, client, manager):
        g = await manager.create_group(name="Choisi")
        assert client.post("/auth/create_account", json=signup("mentoré", group_id=[g.id])).json()["success"]


class TestSignupRateLimit:

    def test_sixth_signup_in_a_minute_is_refused(self, client):
        limiter.reset()
        limiter.enabled = True
        try:
            codes = [client.post("/auth/create_account", json=signup("mentoré")).status_code for _ in range(7)]
        finally:
            limiter.enabled = False
            limiter.reset()
        assert 429 in codes and codes[:5] == [200] * 5          # 5 passent, puis 429


class TestAvailableMentorsPath:

    async def test_bachelor_refused_when_a_mentor_has_room(self, client, manager):
        mentor = await manager.create_user(
            "mentor", nom="a", prenom="b", username=f"m_{uuid4().hex[:6]}", email=f"m_{uuid4().hex[:6]}@t.com",
            telephone=f"+2299{uuid4().int % 10**8:08d}", filiere="GL")
        await manager.create_group(name="Avec mentor", mentor_id=mentor.id)      # un mentor avec de la place
        out = client.post("/auth/create_account", json=signup("mentoré", new_group_name="Autre")).json()
        assert out["success"] is False and out["code"] == "GroupsAvailable"
        assert str(mentor.id) in {str(k) for k in out["mentors"]}                 # la liste des mentors est renvoyée
        assert out["groups"] == []                                                # aucun groupe sans mentor


class TestSignupProfilePhoto:
    """Non-régression : la photo choisie à l'inscription doit être ENREGISTRÉE sur le compte
    (profile_path était déclaré exclude=True : il disparaissait de model_dump et le compte gardait l'image par défaut)."""

    async def test_uploaded_photo_is_saved_on_the_account(self, client, manager):
        up = client.post("/auth/uploads/profile_img", files={"file": ("moi.png", b"\x89PNGdata", "image/png")}).json()
        assert up["success"]
        body = signup("mentoré", new_group_name="Photo", profile_path=up["name"])
        assert client.post("/auth/create_account", json=body).json()["success"] is True
        me = (await manager.list_user(username=body["username"], limit=1))[0]
        assert me.profile_path == up["name"]

    async def test_no_photo_gives_default(self, client, manager):
        from kplonmi.configs.config import DEFAULT_PROFILE
        body = signup("mentoré", new_group_name="Sans photo")
        assert client.post("/auth/create_account", json=body).json()["success"] is True
        me = (await manager.list_user(username=body["username"], limit=1))[0]
        assert me.profile_path == DEFAULT_PROFILE

    async def test_unknown_photo_refused(self, client):
        body = signup("mentoré", new_group_name="Faux", profile_path="n_existe_pas.png")
        assert client.post("/auth/create_account", json=body).json()["success"] is False
