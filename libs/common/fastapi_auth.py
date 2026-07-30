"""Dependencias FastAPI reutilizables para exigir un rol mínimo a partir del
JWT emitido por auth_service. Cada servicio decodifica el token de forma
independiente (mismo `JWT_SECRET` compartido) en vez de confiar en un rol
que le pasen otros servicios.
"""
from __future__ import annotations

from fastapi import Header, HTTPException, status

from common.jwt_utils import InvalidTokenException, decode_access_token, role_from_token
from common.schemas import Role, TokenPayload
from common.settings import Settings


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    prefix = "Bearer "
    if not authorization.startswith(prefix):
        return None
    return authorization[len(prefix) :].strip()


def get_role_dependency(settings: Settings, minimum_role: Role):
    """Crea una dependencia FastAPI que exige `minimum_role` o superior."""

    def _dependency(authorization: str | None = Header(default=None)) -> Role:
        token = _extract_bearer_token(authorization)
        role = role_from_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        if not role.at_least(minimum_role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Se requiere rol '{minimum_role.value}' o superior",
            )
        return role

    return _dependency


def get_current_role(settings: Settings):
    """Dependencia que resuelve el rol del caller sin exigir un mínimo
    (usuarios sin token válido quedan como PUBLIC)."""

    def _dependency(authorization: str | None = Header(default=None)) -> Role:
        token = _extract_bearer_token(authorization)
        return role_from_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)

    return _dependency


def get_optional_identity_dependency(settings: Settings):
    """Dependencia que devuelve el `TokenPayload` si hay un JWT válido, o
    `None` si no hay token / es inválido (caller anónimo => rol public)."""

    def _dependency(authorization: str | None = Header(default=None)) -> TokenPayload | None:
        token = _extract_bearer_token(authorization)
        if not token:
            return None
        try:
            return decode_access_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        except InvalidTokenException:
            return None

    return _dependency


def get_current_user_dependency(settings: Settings):
    """Dependencia que exige un JWT válido y devuelve su payload completo
    (username, display_name, role) — para endpoints tipo `/me`."""

    def _dependency(authorization: str | None = Header(default=None)) -> TokenPayload:
        token = _extract_bearer_token(authorization)
        if not token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="No autenticado")
        try:
            return decode_access_token(token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
        except InvalidTokenException as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido o expirado") from exc

    return _dependency
