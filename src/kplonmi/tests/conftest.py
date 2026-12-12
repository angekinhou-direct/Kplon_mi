#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""


"""Fixtures partagées par test_db_v2.py, test_routes_v2.py et test_ws.py."""

from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from kplonmi.managers.db_manager import DBManager
from kplonmi.managers.models import AcountType, UsagePlan
from kplonmi.api import router as router_module
from kplonmi.api import auth_router as auth_module
from kplonmi.api import ws_router as ws_module
from kplonmi.api import current_user as current_user_module
import kplonmi.api.state as state_module
from kplonmi.utils.limiter import limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded


@pytest.fixture(scope="module")
def manager(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("kplonmi_v2") / "test.db"
    return DBManager(f"sqlite+aiosqlite:///{db_path}")


@pytest.fixture(scope="module", autouse=True)
async def _dispose_manager(manager):
    yield
    try:
        await manager.engine.dispose()
    except Exception:
        pass


@pytest.fixture(scope="module")
def app(manager):
    async def _fake_get_db_manager():
        return manager

    original_state = state_module.get_db_manager
    state_module.get_db_manager = _fake_get_db_manager
    modules = (router_module, auth_module, ws_module, current_user_module)
    saved = {m: m.get_db_manager for m in modules}
    for m in modules:
        m.get_db_manager = _fake_get_db_manager

    # WSManager neuf pour ce module de test
    original_wsm = state_module._ws_manager
    state_module._ws_manager = None

    application = FastAPI()
    application.state.limiter = limiter
    application.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    limiter.enabled = False          # les tests créent beaucoup de comptes ; test_signup_group.py le réactive
    application.include_router(auth_module.router, prefix="/auth")
    application.include_router(router_module.router)
    application.include_router(ws_module.router, prefix="/ws")
    yield application

    state_module.get_db_manager = original_state
    state_module._ws_manager = original_wsm
    for m, fn in saved.items():
        m.get_db_manager = fn


@pytest.fixture(scope="module")
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def mk_user(manager):
    """Fabrique d'utilisateurs uniques : `await mk_user("mentor", filiere="GL")`."""
    async def _make(role: str = "mentore", filiere: str = "GL", **extra):
        tag = uuid4().hex[:8]
        if role == "admin":
            existing = await manager.list_user(acount_type=AcountType.ADMIN, limit=1)
            if existing:
                return existing[0]
        u = await manager.create_user(
            role,
            nom=f"N{tag}", prenom=f"P{tag}",
            username=f"u_{tag}", email=f"{tag}@test.com",
            telephone=f"+2299{uuid4().int % 10**8:08d}",
            filiere=filiere, plan=UsagePlan.FREE, **extra,
        )
        assert u is not None and u.id is not None
        return u
    return _make


@pytest.fixture
def as_user(app):
    """Simule l'utilisateur du token : `as_user(user)` puis les appels de route agissent « en tant que » user."""
    from kplonmi.api.current_user import get_current_user

    def _set(user):
        app.dependency_overrides[get_current_user] = lambda: user
    yield _set
    app.dependency_overrides.clear()


@pytest.fixture
def ws_url(app):
    """`ws_url("conv", user)` -> URL de WebSocket avec un ticket valide pour cet utilisateur."""
    from kplonmi.api.state import get_ws_manager

    def _url(channel: str, user) -> str:
        return f"/ws/{channel}?ticket={get_ws_manager().issue_ticket(user.id)}"
    return _url
