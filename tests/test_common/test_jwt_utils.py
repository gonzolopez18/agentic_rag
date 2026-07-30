from __future__ import annotations

import time

from common.jwt_utils import create_access_token, decode_access_token, role_from_token
from common.schemas import Role

SECRET = "test-secret"


def test_create_and_decode_roundtrip():
    token = create_access_token(
        username="ana", display_name="Ana Admin", role=Role.ADMIN, secret=SECRET, expire_minutes=5
    )
    payload = decode_access_token(token, secret=SECRET)
    assert payload.sub == "ana"
    assert payload.display_name == "Ana Admin"
    assert payload.role == Role.ADMIN
    assert payload.exp > time.time()


def test_role_from_token_returns_public_when_missing():
    assert role_from_token(None, secret=SECRET) == Role.PUBLIC


def test_role_from_token_returns_public_when_invalid():
    assert role_from_token("not-a-real-jwt", secret=SECRET) == Role.PUBLIC


def test_role_from_token_returns_public_when_wrong_secret():
    token = create_access_token(
        username="ana", display_name="Ana", role=Role.ADMIN, secret=SECRET, expire_minutes=5
    )
    assert role_from_token(token, secret="otro-secreto-distinto") == Role.PUBLIC


def test_role_from_token_valid_returns_real_role():
    token = create_access_token(
        username="carlos", display_name="Carlos Crew", role=Role.CREW, secret=SECRET, expire_minutes=5
    )
    assert role_from_token(token, secret=SECRET) == Role.CREW


def test_expired_token_is_treated_as_public():
    token = create_access_token(
        username="ana", display_name="Ana", role=Role.ADMIN, secret=SECRET, expire_minutes=-1
    )
    assert role_from_token(token, secret=SECRET) == Role.PUBLIC
