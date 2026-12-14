#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""


"""
Tests d'intégration complets des routes du router.py.

Prérequis :
    pip install pytest-asyncio
    pytest.ini : asyncio_mode = auto

Lance :
    pytest test_routes.py -v -s
"""

import json
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kplonmi.managers.db_manager import DBManager
from kplonmi.managers.models import (
    AcountType, UsagePlan, MessageSource, HubDocSource, CommunityType,
)

# --- Adapte ces imports à ton arborescence réelle ---
from kplonmi.api import router as router_module
from kplonmi.api import auth_router as auth_module
from kplonmi.api import ws_router as ws_module
import kplonmi.api.state as state_module

ADMIN_PLAIN = "super-admin-secret"


# ======================================================================
# Fixtures
# ======================================================================

@pytest.fixture(scope="module")
def admin_plain():
    return ADMIN_PLAIN


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("kplonmi_db")
    db_path = tmp_dir / "test.db"
    db_url = f"sqlite+aiosqlite:///{db_path}"
    return DBManager(db_url)


@pytest.fixture(scope="module", autouse=True)
async def _dispose_manager(manager):
    yield
    try:
        await manager.engine.dispose()
    except Exception:
        pass


@pytest.fixture(scope="module")
def app(manager, admin_plain):
    """App de test : les 3 routers (auth publique, REST principal, WebSocket)."""
    from kplonmi.utils.crypto_utils import hashpw

    # Le mot de passe admin se vérifie dans api/_state.py : bcrypt(sha256_hex(mot de passe)) (le sha256 est fait par hashpw)
    from kplonmi.api import _state as state_secrets
    original_key = state_secrets.ADMIN_SECRET_KEY
    state_secrets.ADMIN_SECRET_KEY = hashpw(admin_plain)

    async def _fake_get_db_manager():
        return manager

    original_state = state_module.get_db_manager
    state_module.get_db_manager = _fake_get_db_manager

    # Chaque module a importé get_db_manager sous son propre nom : on les remplace tous
    modules = (router_module, auth_module, ws_module)
    saved = {m: m.get_db_manager for m in modules}
    for m in modules:
        m.get_db_manager = _fake_get_db_manager

    from kplonmi.utils.limiter import limiter
    limiter.enabled = False          # beaucoup de créations de compte : limite testée à part (test_signup_group.py)
    application = FastAPI()
    application.include_router(auth_module.router, prefix="/auth")
    application.include_router(router_module.router)
    application.include_router(ws_module.router, prefix="/ws")

    yield application

    state_secrets.ADMIN_SECRET_KEY = original_key
    state_module.get_db_manager = original_state
    for m, fn in saved.items():
        m.get_db_manager = fn


@pytest.fixture(scope="module")
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
async def sender_id(manager, as_user):
    """Crée un utilisateur 'sender' isolé pour un test (un par test) ; les appels agissent en son nom (token simulé)."""
    tag = uuid4().hex[:8]
    u = await manager.create_user(
        "mentor",
        nom="S", prenom="S",
        username=f"sender_{tag}",
        email=f"sender_{tag}@test.com",
        telephone=f"+2299{uuid4().int % 10**8:08d}",
        filiere="F", plan=UsagePlan.FREE,
    )
    assert u is not None, "create_user a échoué silencieusement"
    assert u.id is not None, "create_user n'a pas retourné d'id"
    as_user(u)
    return u.id


# ======================================================================
# Helpers
# ======================================================================

def payload_create_account(
    acount_type, username, email, telephone,
    password="pass1234", secret="sec1", secret2="sec2",
    secret_question="Q1", secret_question2="Q2",
    nom="N", prenom="P", filiere="F",
    mentor_id=None, group_id=None, admin_password=None,
    profile_path=None, plan="free",
):
    return {
        "acount_type": acount_type,
        "nom": nom, "prenom": prenom,
        "username": username, "email": email, "telephone": telephone,
        "filiere": filiere, "password": password,
        "secret": secret, "secret2": secret2,
        "secret_question": secret_question, "secret_question2": secret_question2,
        "plan": plan, "mentor_id": mentor_id,
        "admin_password": admin_password, "profile_path": profile_path,
        "group_id": group_id if group_id is not None else [],
    }


def payload_login(username, tel_or_email, password, is_mail=True, admin_password=None):
    return {
        "username": username, "tel_or_email": tel_or_email,
        "is_mail": is_mail, "password": password,
        "admin_password": admin_password,
    }


# ======================================================================
# Auth : create_account
# ======================================================================

class TestCreateAccount:

    def test_create_admin_ok(self, client, admin_plain):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.ADMIN, "admin1", "admin1@test.com", "+22910000001",
            admin_password=admin_plain,
        ))
        body = r.json()
        assert body["success"] is True
        assert body["token"] is not None

    def test_create_admin_without_admin_password(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.ADMIN, "admin_x", "adminx@test.com", "+22910000010",
            admin_password=None,
        ))
        assert r.json()["success"] is False

    def test_create_admin_wrong_admin_password(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.ADMIN, "admin_y", "adminy@test.com", "+22910000011",
            admin_password="mauvais-secret",
        ))
        assert r.json()["success"] is False

    def test_create_second_admin_refused(self, client, admin_plain):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.ADMIN, "admin2", "admin2@test.com", "+22910000002",
            admin_password=admin_plain,
        ))
        assert r.json()["success"] is False

    def test_create_mentor_ok(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor1", "m1@test.com", "+22910000003",
            plan=UsagePlan.STANDARD,
        ))
        body = r.json()
        assert body["success"] is True
        assert body["token"] is not None

    def test_create_mentore_without_mentor_ok(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentore1", "mt1@test.com", "+22910000004",
        ))
        assert r.json()["success"] is True

    async def test_create_mentore_with_mentor_ok(self, client, manager):
        mentors = await manager.list_user(acount_type=AcountType.MENTOR, limit=1)
        assert mentors
        mid = mentors[0].id
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentore2", "mt2@test.com", "+22910000005",
            mentor_id=mid,
        ))
        assert r.json()["success"] is True

    def test_create_mentore_with_unknown_mentor(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentore3", "mt3@test.com", "+22910000006",
            mentor_id=99999,
        ))
        assert r.json()["success"] is False

    def test_create_mentor_with_mentor_id(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor_x", "mx@test.com", "+22910000007",
            mentor_id=1,
        ))
        assert r.json()["success"] is False

    def test_create_duplicate_username(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentor1", "dup1@test.com", "+22910000008",
        ))
        assert r.json()["success"] is False

    def test_create_duplicate_email(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "dup2", "m1@test.com", "+22910000009",
        ))
        assert r.json()["success"] is False

    def test_create_duplicate_telephone(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "dup3", "dup3@test.com", "+22910000003",
        ))
        assert r.json()["success"] is False

    async def test_create_mentor_with_group_id(self, client, manager):
        group = await manager.create_group(name="Groupe A")
        assert group is not None
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor_grp", "mgrp@test.com", "+22910000020",
            plan=UsagePlan.STANDARD, group_id=[group.id],
        ))
        assert r.json()["success"] is True
        users = await manager.list_user(username="mentor_grp")
        assert users
        uid = users[0].id
        groups = await manager.list_groups(ids=[group.id])
        # Un mentor est stocké dans Group.mentor_id, pas dans mentores_id
        assert uid == groups[0].mentor_id

    async def test_create_mentor_group_already_taken(self, client, manager):
        group = await manager.create_group(name="Groupe pris")

        r1 = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor_a", "ma@test.com", "+22910000030",
            plan=UsagePlan.STANDARD, group_id=[group.id],
        ))
        assert r1.json()["success"] is True

        r2 = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor_b", "mb@test.com", "+22910000031",
            plan=UsagePlan.STANDARD, group_id=[group.id],
        ))
        body2 = r2.json()
        assert body2["success"] is False
        assert "déjà un mentor" in body2["message"]

        # Rien n'a été créé
        assert not await manager.list_user(username="mentor_b")
        # Le groupe est toujours attribué au premier
        groups = await manager.list_groups(ids=[group.id])
        users_a = await manager.list_user(username="mentor_a")
        assert groups[0].mentor_id == users_a[0].id

    async def test_create_mentor_unknown_group(self, client, manager):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "mentor_z", "mz@test.com", "+22910000032",
            plan=UsagePlan.STANDARD, group_id=[99999],
        ))
        body = r.json()
        assert body["success"] is False
        assert "inexistant" in body["message"]
        assert not await manager.list_user(username="mentor_z")

    async def test_create_mentor_two_groups_one_taken_is_atomic(self, client, manager):
        """Rollback complet : le 1er groupe libre ne doit pas être attribué."""
        g_ok = await manager.create_group(name="Libre")
        g_prend = await manager.create_group(name="Occupé")

        r1 = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "occupant", "occ@test.com", "+22910000102",
            plan=UsagePlan.STANDARD, group_id=[g_prend.id],
        ))
        assert r1.json()["success"] is True

        r2 = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTOR, "atomic_c", "ac@test.com", "+22910000103",
            plan=UsagePlan.STANDARD, group_id=[g_ok.id, g_prend.id],
        ))
        assert r2.json()["success"] is False

        # Rollback complet : le user n'existe pas, g_ok n'a PAS été touché
        assert not await manager.list_user(username="atomic_c")
        g_libre = await manager.list_groups(ids=[g_ok.id])
        assert g_libre[0].mentor_id is None

    async def test_create_mentore_with_group_id(self, client, manager):
        group = await manager.create_group(name="Groupe B")
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentore_grp", "mtgrp@test.com", "+22910000021",
            group_id=[group.id],
        ))
        assert r.json()["success"] is True
        users = await manager.list_user(username="mentore_grp")
        assert users
        uid = users[0].id
        groups = await manager.list_groups(ids=[group.id])
        members = json.loads(groups[0].mentores_id or "[]")
        assert uid in members
        # Un mentoré ne devient PAS mentor du groupe
        assert groups[0].mentor_id is None

    async def test_create_mentore_two_groups_one_full_is_atomic(self, client, manager):
        """Rollback complet : le 1er groupe libre ne doit pas être touché."""
        from kplonmi.configs.config import MAX_GROUP
        g_ok = await manager.create_group(name="Libre2")
        g_full = await manager.create_group(
            name="Plein", n_member=MAX_GROUP, is_full=True,
        )

        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "atomic_m", "am@test.com", "+22910000104",
            group_id=[g_ok.id, g_full.id],
        ))
        assert r.json()["success"] is False
        assert not await manager.list_user(username="atomic_m")
        g = await manager.list_groups(ids=[g_ok.id])
        assert json.loads(g[0].mentores_id or "[]") == []

    def test_create_with_unknown_group_id(self, client):
        r = client.post("/auth/create_account", json=payload_create_account(
            AcountType.MENTORE, "mentore_badgrp", "mtbg@test.com", "+22910000022",
            group_id=[99999],
        ))
        assert r.json()["success"] is False

    def test_create_missing_fields_422(self, client):
        r = client.post("/auth/create_account", json={})
        assert r.status_code == 422


# ======================================================================
# Auth : login
# ======================================================================

class TestLogin:

    def test_login_ok(self, client):
        r = client.post("/auth/login", json=payload_login(
            "mentor1", "m1@test.com", "pass1234",
        ))
        body = r.json()
        assert body["success"] is True
        assert body["token"] is not None

    def test_login_wrong_password(self, client):
        r = client.post("/auth/login", json=payload_login(
            "mentor1", "m1@test.com", "mauvais",
        ))
        assert r.json()["success"] is False

    def test_login_unknown_user(self, client):
        r = client.post("/auth/login", json=payload_login(
            "inconnu", "inconnu@test.com", "peu importe",
        ))
        assert r.json()["success"] is False

    def test_login_missing_fields(self, client):
        r = client.post("/auth/login", json={
            "username": "", "tel_or_email": "", "is_mail": True,
            "password": "", "admin_password": None,
        })
        assert r.json()["success"] is False

    def test_login_admin_without_admin_password(self, client):
        r = client.post("/auth/login", json=payload_login(
            "admin1", "admin1@test.com", "pass1234",
        ))
        assert r.json()["success"] is False

    def test_login_admin_ok(self, client, admin_plain):
        r = client.post("/auth/login", json=payload_login(
            "admin1", "admin1@test.com", "pass1234", admin_password=admin_plain,
        ))
        body = r.json()
        assert body["success"] is True
        assert body["token"] is not None

    def test_login_admin_wrong_admin_password(self, client):
        r = client.post("/auth/login", json=payload_login(
            "admin1", "admin1@test.com", "pass1234", admin_password="mauvais",
        ))
        assert r.json()["success"] is False

    def test_login_by_phone(self, client):
        r = client.post("/auth/login", json=payload_login(
            "mentor1", "+22910000003", "pass1234", is_mail=False,
        ))
        assert r.json()["success"] is True


# ======================================================================
# Auth : reset password / secrets / get_secret_question
# ======================================================================

class TestResetPassword:

    def test_reset_password_ok(self, client):
        r = client.post("/auth/reset-password", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "new_password": "nouveau_pass",
            "secret1": "sec1", "secret2": "sec2",
        })
        assert r.json()["success"] is True

        r = client.post("/auth/login", json=payload_login(
            "mentor1", "m1@test.com", "nouveau_pass",
        ))
        assert r.json()["success"] is True

    def test_reset_password_wrong_secret1(self, client):
        r = client.post("/auth/reset-password", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "new_password": "encore_autre",
            "secret1": "mauvais", "secret2": "sec2",
        })
        assert r.json()["success"] is False

    def test_reset_password_wrong_secret2(self, client):
        r = client.post("/auth/reset-password", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "new_password": "encore_autre",
            "secret1": "sec1", "secret2": "mauvais",
        })
        assert r.json()["success"] is False

    def test_reset_password_missing_fields(self, client):
        r = client.post("/auth/reset-password", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "new_password": "",
            "secret1": "", "secret2": "",
        })
        assert r.json()["success"] is False


class TestSecretQuestions:

    def test_get_secret_question1_ok(self, client):
        r = client.post("/auth/get_secret_question1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass", "secret1": "sec1",
        })
        body = r.json()
        assert body["success"] is True
        assert body["data"] == "Q1"

    def test_get_secret_question1_wrong_password(self, client):
        r = client.post("/auth/get_secret_question1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "mauvais", "secret1": "sec1",
        })
        assert r.json()["success"] is False

    def test_get_secret_question1_wrong_secret1(self, client):
        r = client.post("/auth/get_secret_question1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass", "secret1": "mauvais",
        })
        assert r.json()["success"] is False

    def test_get_secret_question2_ok(self, client):
        r = client.post("/auth/get_secret_question2", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass", "secret2": "sec2",
        })
        body = r.json()
        assert body["success"] is True
        assert body["data"] == "Q2"

    def test_get_secret_question2_wrong_password(self, client):
        r = client.post("/auth/get_secret_question2", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "mauvais", "secret2": "sec2",
        })
        assert r.json()["success"] is False


class TestResetSecret:

    def test_reset_secret1_ok(self, client):
        r = client.post("/auth/reset-secret1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass",
            "new_secret1": "sec1_v2", "secret2": "sec2",
        })
        assert r.json()["success"] is True

        r = client.post("/auth/get_secret_question1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass", "secret1": "sec1_v2",
        })
        assert r.json()["success"] is True

    def test_reset_secret1_wrong_password(self, client):
        r = client.post("/auth/reset-secret1", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "mauvais",
            "new_secret1": "autre", "secret2": "sec2",
        })
        assert r.json()["success"] is False

    def test_reset_secret2_ok(self, client):
        r = client.post("/auth/reset-secret2", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass",
            "secret1": "sec1_v2", "new_secret2": "sec2_v2",
        })
        assert r.json()["success"] is True

        r = client.post("/auth/get_secret_question2", json={
            "username": "mentor1", "tel_or_email": "m1@test.com",
            "is_mail": True, "password": "nouveau_pass", "secret2": "sec2_v2",
        })
        assert r.json()["success"] is True


# ======================================================================
# Token
# ======================================================================

class TestToken:

    def test_refresh_ok(self, client):
        r = client.post("/auth/login", json=payload_login(
            "mentor1", "m1@test.com", "nouveau_pass",
        ))
        token = r.json()["token"]

        r = client.post("/auth/token/refresh", json={"token": token})
        body = r.json()
        assert body["success"] is True
        assert body["username"] == "mentor1"
        assert body["token"] is not None

    def test_refresh_invalid_token(self, client):
        r = client.post("/token/refresh", json={"token": "pas.un.jwt"})
        assert r.status_code != 200 or r.json().get("success") is False

    def test_refresh_empty_token(self, client):
        r = client.post("/token/refresh", json={"token": ""})
        assert r.status_code != 200 or r.json().get("success") is False


# ======================================================================
# Uploads
# ======================================================================

class TestUploads:

    def test_upload_profile_img(self, client):
        files = {"file": ("photo.png", b"\x89PNG\r\n\x1a\n" + b"contenu binaire", "image/png")}
        r = client.post("/auth/uploads/profile_img", files=files)
        body = r.json()
        assert body["success"] is True
        assert body["name"]

    async def test_upload_conv_group_docs_unknown_id(self, client, sender_id):
        files = [("file", ("doc.txt", b"hello", "text/plain"))]
        json_data = json.dumps({
            "id": 99999, "sender_id": sender_id,
            "receiver_id": [], "for_group": True,
        })
        r = client.post(
            "/uploads/conv_group_docs",
            files=files,
            data={"json_data": json_data},
        )
        assert r.status_code in (404, 406)     # groupe inconnu : 404 (erreur nommée)

    def test_upload_conv_group_docs_invalid_json(self, client, sender_id):
        files = [("file", ("doc.txt", b"hello", "text/plain"))]
        r = client.post(
            "/uploads/conv_group_docs",
            files=files,
            data={"json_data": "pas du json"},
        )
        assert r.status_code == 406

    async def test_upload_conv_group_docs_one_file(self, client, manager, sender_id):
        group = await manager.create_group(name="Upload G1", mentor_id=sender_id)
        files = [("file", ("doc.txt", b"hello", "text/plain"))]
        json_data = json.dumps({
            "id": group.id, "sender_id": sender_id,
            "receiver_id": [], "for_group": True,
        })
        r = client.post(
            "/uploads/conv_group_docs",
            files=files,
            data={"json_data": json_data},
        )
        body = r.json()
        assert body["success"] is True
        assert len(body["names"]) == 1
        first = list(body["names"].values())[0]
        assert first["success"] is True
        assert first["name"]

    async def test_upload_conv_group_docs_multiple_files(self, client, manager, sender_id):
        group = await manager.create_group(name="Upload G2", mentor_id=sender_id)
        files = [
            ("file", ("a.txt", b"aaa", "text/plain")),
            ("file", ("b.txt", b"bbb", "text/plain")),
            ("file", ("c.txt", b"ccc", "text/plain")),
        ]
        json_data = json.dumps({
            "id": group.id, "sender_id": sender_id,
            "receiver_id": [], "for_group": True,
        })
        r = client.post(
            "/uploads/conv_group_docs",
            files=files,
            data={"json_data": json_data},
        )
        body = r.json()
        assert body["success"] is True
        assert len(body["names"]) == len(files)

        msgs = await manager.list_messages(group_ids=[group.id])
        assert len(msgs) == len(files)

    async def test_upload_conv_group_docs_has_distinct_fids(
        self, client, manager, sender_id
    ):
        """Régression : fids distincts même avec plusieurs fichiers."""
        group = await manager.create_group(name="FID unique", mentor_id=sender_id)
        files = [
            ("file", ("a.txt", b"a", "text/plain")),
            ("file", ("b.txt", b"b", "text/plain")),
            ("file", ("c.txt", b"c", "text/plain")),
        ]
        json_data = json.dumps({
            "id": group.id, "sender_id": sender_id,
            "receiver_id": [], "for_group": True,
        })
        body = client.post(
            "/uploads/conv_group_docs",
            files=files,
            data={"json_data": json_data},
        ).json()
        assert body["success"] is True
        assert len(body["names"]) == 3
        assert len(set(body["names"].keys())) == 3

    async def test_upload_public_group_docs_public_ok(self, client, sender_id):
        files = [("file", ("pub.txt", b"pub", "text/plain"))]
        json_data = json.dumps({
            "sender_id": sender_id, "public": True, "group_id": None,
        })
        r = client.post(
            "/uploads/public_group_docs_hub",
            files=files,
            data={"json_data": json_data},
        )
        assert r.json()["success"] is True

    async def test_upload_public_group_docs_group_ok(self, client, manager, sender_id):
        group = await manager.create_group(name="Hub G1", mentor_id=sender_id)
        files = [("file", ("gh.txt", b"gh", "text/plain"))]
        json_data = json.dumps({
            "sender_id": sender_id, "public": False, "group_id": group.id,
        })
        r = client.post(
            "/uploads/public_group_docs_hub",
            files=files,
            data={"json_data": json_data},
        )
        assert r.json()["success"] is True


    async def test_upload_public_group_docs_unknown_group(self, client, sender_id):
        files = [("file", ("pub.txt", b"pub", "text/plain"))]
        json_data = json.dumps({
            "sender_id": sender_id, "public": False, "group_id": 99999,
        })
        r = client.post(
            "/uploads/public_group_docs_hub",
            files=files,
            data={"json_data": json_data},
        )
        assert r.status_code == 406

    async def test_upload_public_group_docs_missing_group_id(self, client, sender_id):
        files = [("file", ("pub.txt", b"pub", "text/plain"))]
        json_data = json.dumps({"sender_id": sender_id, "public": False})
        r = client.post(
            "/uploads/public_group_docs_hub",
            files=files,
            data={"json_data": json_data},
        )
        assert r.status_code == 406

    async def test_upload_public_group_docs_has_distinct_fids(self, client, sender_id):
        files = [
            ("file", ("p1.txt", b"p1", "text/plain")),
            ("file", ("p2.txt", b"p2", "text/plain")),
        ]
        json_data = json.dumps({
            "sender_id": sender_id, "public": True, "group_id": None,
        })
        body = client.post(
            "/uploads/public_group_docs_hub",
            files=files,
            data={"json_data": json_data},
        ).json()
        assert body["success"] is True
        assert len(body["names"]) == 2
        assert len(set(body["names"].keys())) == 2


# ======================================================================
# Download
# ======================================================================

class TestDownload:

    async def test_download_unknown_file(self, client, sender_id):   # route protégée : il faut un utilisateur
        r = client.post("/download", json={
            "name": "inexistant.xyz", "for_": "profile_img", "download": False,
        })
        assert r.status_code == 404

    async def test_download_uploaded_profile(self, client, sender_id):   # route protégée : il faut un utilisateur
        files = {"file": ("to_dl.png", b"\x89PNG\r\n\x1a\n" + b"blob", "image/png")}
        up = client.post("/auth/uploads/profile_img", files=files).json()
        assert up["success"]
        r = client.post("/download", json={
            "name": up["name"], "for_": "profile_img", "download": False,
        })
        assert r.status_code == 200

    async def test_download_uploaded_profile_as_attachment(self, client, sender_id):   # route protégée : il faut un utilisateur
        files = {"file": ("to_dl2.png", b"\x89PNG\r\n\x1a\n" + b"blob2", "image/png")}
        up = client.post("/auth/uploads/profile_img", files=files).json()
        r = client.post("/download", json={
            "name": up["name"], "for_": "profile_img", "download": True,
        })
        assert r.status_code == 200
        assert "attachment" in r.headers.get("content-disposition", "")

    async def test_download_path_traversal_refused(self, client, sender_id):   # route protégée : il faut un utilisateur
        r = client.post("/download", json={
            "name": "../../etc/passwd", "for_": "profile_img", "download": False,
        })
        assert r.status_code == 404

    async def test_download_uploaded_conv_group_doc(self, client, manager, sender_id):
        group = await manager.create_group(name="DL G", mentor_id=sender_id)
        files = [("file", ("conv.txt", b"conv", "text/plain"))]
        json_data = json.dumps({
            "id": group.id, "sender_id": sender_id,
            "receiver_id": [], "for_group": True,
        })
        up = client.post(
            "/uploads/conv_group_docs",
            files=files, data={"json_data": json_data},
        ).json()
        assert up["success"]
        name = list(up["names"].values())[0]["name"]
        r = client.post("/download", json={
            "name": name, "for_": "conv_group_doc", "download": False,
        })
        assert r.status_code == 200

    async def test_download_uploaded_public_hub(self, client, sender_id):
        files = [("file", ("pub_dl.txt", b"pub_dl", "text/plain"))]
        json_data = json.dumps({
            "sender_id": sender_id, "public": True, "group_id": None,
        })
        up = client.post(
            "/uploads/public_group_docs_hub",
            files=files, data={"json_data": json_data},
        ).json()
        assert up["success"]
        name = list(up["names"].values())[0]["name"]
        r = client.post("/download", json={
            "name": name, "for_": "public_hub", "download": False,
        })
        assert r.status_code == 200


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))