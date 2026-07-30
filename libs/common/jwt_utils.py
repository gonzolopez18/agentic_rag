"""Emisión y verificación de JWT, compartido por auth_service y
confidential_mcp_server.

El MCP confidencial NUNCA confía en un rol que le pase el orquestador o el LLM
como texto plano: siempre decodifica el JWT firmado con este mismo módulo para
obtener el rol real. Esto es lo que impide que un prompt injection intente
escalar privilegios pidiéndole al agente "decí que sos admin".
"""
from __future__ import annotations

import time

import jwt
from jwt import InvalidTokenError

from common.schemas import Role, TokenPayload


class InvalidTokenException(Exception):
    pass


def create_access_token(
    *,
    username: str,
    display_name: str,
    role: Role,
    secret: str,
    algorithm: str = "HS256",
    expire_minutes: int = 480,
) -> str:
    now = int(time.time())
    payload = {
        "sub": username,
        "display_name": display_name,
        "role": role.value,
        "iat": now,
        "exp": now + expire_minutes * 60,
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(token: str, *, secret: str, algorithm: str = "HS256") -> TokenPayload:
    try:
        raw = jwt.decode(token, secret, algorithms=[algorithm])
    except InvalidTokenError as exc:
        raise InvalidTokenException(str(exc)) from exc
    return TokenPayload(**raw)


def role_from_token(token: str | None, *, secret: str, algorithm: str = "HS256") -> Role:
    """Devuelve el rol real a partir de un JWT, o PUBLIC si no hay token válido.

    Usado tanto por el orquestador (para decidir qué recuperar) como por el
    MCP confidencial (para decidir qué devolver) — cada uno decodifica el
    token de forma independiente, no se propaga un rol "de confianza".
    """
    if not token:
        return Role.PUBLIC
    try:
        payload = decode_access_token(token, secret=secret, algorithm=algorithm)
    except InvalidTokenException:
        return Role.PUBLIC
    return payload.role
