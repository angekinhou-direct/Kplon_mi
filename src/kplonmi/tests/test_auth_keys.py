"""Non-régression : le token émis au login doit être accepté par les routes protégées (bug n°1 de BACKEND_BUGS.md)."""
import os
import time
from jose import jwt
from kplonmi.api import _state
from kplonmi.api.state import get_auth_depends
from kplonmi.configs.config import TOKEN_LIFETIME
from kplonmi.utils.jwt_utils import create_token, verify_token, verify_token_allow_expired
import pytest
from fastapi import HTTPException


def test_login_key_equals_verify_key():
    assert get_auth_depends().key == _state.ADMIN_JWT_KEYS


def test_token_roundtrip_and_lifetime_in_seconds():
    tok = create_token(data={"username": "bob"}, key=_state.ADMIN_JWT_KEYS, exp=TOKEN_LIFETIME, not_before=1)
    assert verify_token(tok, _state.ADMIN_JWT_KEYS) == "bob"
    claims = jwt.get_unverified_claims(tok)
    assert 3500 < claims["exp"] - time.time() <= TOKEN_LIFETIME


def test_jwt_key_is_stable():
    import hashlib
    raw = os.getenv(_state.ADMIN_JWT_KEYS_ENV)
    assert _state.ADMIN_JWT_KEYS == hashlib.sha256(raw.encode()).hexdigest()


def test_admin_password_check():
    assert _state.check_admin_password(os.getenv(_state.ADMIN_SECRET_KEY_ENV)) is True
    assert _state.check_admin_password("faux") is False
    assert _state.check_admin_password(None) is False
    assert _state.check_admin_password("x" * 200) is False          # n'explose plus (avant : ValueError 500)


def test_refresh_accepts_recently_expired_only():
    now = int(time.time())
    key = _state.ADMIN_JWT_KEYS
    recent = jwt.encode({"sub": "bob", "exp": now - 60, "iat": now - 3600}, key, algorithm="HS256")
    old = jwt.encode({"sub": "bob", "exp": now - 30 * 86400, "iat": now - 31 * 86400}, key, algorithm="HS256")
    forged = jwt.encode({"sub": "bob", "exp": now - 60}, "autre-cle", algorithm="HS256")
    assert verify_token_allow_expired(recent, key, 7 * 86400) == "bob"
    for bad in (old, forged):
        with pytest.raises(HTTPException):
            verify_token_allow_expired(bad, key, 7 * 86400)
