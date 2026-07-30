"""Verificación de JWT propia del MCP confidencial.

Nunca confía en un rol que le pase el orquestador (ni, por extensión, en lo
que un LLM le "diga" que pase): decodifica y valida la firma del JWT él
mismo, con el mismo `JWT_SECRET` que usa auth_service para emitirlos.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from common.jwt_utils import InvalidTokenException, decode_access_token
from common.schemas import Role
from common.settings import Settings


@dataclass
class AuthResult:
    ok: bool
    username: str = ""
    role: Role | None = None
    allowed_min_roles: list[str] = field(default_factory=list)


def authorize(auth_token: str, settings: Settings) -> AuthResult:
    if not auth_token:
        return AuthResult(ok=False)

    try:
        payload = decode_access_token(auth_token, secret=settings.jwt_secret, algorithm=settings.jwt_algorithm)
    except InvalidTokenException:
        return AuthResult(ok=False)

    if payload.role == Role.ADMIN:
        allowed = ["admin", "crew"]
    elif payload.role == Role.CREW:
        allowed = ["crew"]
    else:
        return AuthResult(ok=False, username=payload.sub, role=payload.role)

    return AuthResult(ok=True, username=payload.sub, role=payload.role, allowed_min_roles=allowed)
