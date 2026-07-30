"""Estos tests son el corazón de la garantía de seguridad del sistema: el
MCP confidencial debe verificar el JWT por su cuenta y nunca confiar en un
rol pasado como texto."""
from __future__ import annotations

from common.jwt_utils import create_access_token
from common.schemas import Role
from common.settings import Settings
from mcp_app.auth import authorize

SECRET = "test-secret-value-long-enough-for-hmac"


def _settings() -> Settings:
    return Settings(jwt_secret=SECRET, jwt_algorithm="HS256")


def _token(role: Role) -> str:
    return create_access_token(
        username="usuario", display_name="Usuario", role=role, secret=SECRET, expire_minutes=5
    )


def test_admin_token_can_see_admin_and_crew_docs():
    result = authorize(_token(Role.ADMIN), _settings())
    assert result.ok is True
    assert set(result.allowed_min_roles) == {"admin", "crew"}


def test_crew_token_can_only_see_crew_docs():
    result = authorize(_token(Role.CREW), _settings())
    assert result.ok is True
    assert result.allowed_min_roles == ["crew"]


def test_public_token_is_denied():
    result = authorize(_token(Role.PUBLIC), _settings())
    assert result.ok is False


def test_missing_token_is_denied():
    result = authorize("", _settings())
    assert result.ok is False


def test_invalid_token_is_denied():
    result = authorize("esto-no-es-un-jwt-valido", _settings())
    assert result.ok is False


def test_token_signed_with_wrong_secret_is_denied():
    forged = create_access_token(
        username="atacante", display_name="Atacante", role=Role.ADMIN,
        secret="otro-secreto-distinto-al-real", expire_minutes=5,
    )
    result = authorize(forged, _settings())
    assert result.ok is False
