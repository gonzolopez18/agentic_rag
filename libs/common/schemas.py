"""Modelos Pydantic compartidos entre servicios (evita duplicar contratos)."""
from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Role(str, Enum):
    """Perfiles soportados, en orden creciente de privilegio."""

    PUBLIC = "public"
    CREW = "crew"
    ADMIN = "admin"

    @property
    def rank(self) -> int:
        return {"public": 0, "crew": 1, "admin": 2}[self.value]

    def at_least(self, other: "Role") -> bool:
        return self.rank >= other.rank


# Roles que pueden crear otros usuarios (solo admin) y roles asignables desde el alta.
ASSIGNABLE_ROLES: tuple[Role, ...] = (Role.ADMIN, Role.CREW)

# Visibilidad de documentos en la colección pública (no confidencial).
Visibility = Literal["public", "internal"]


def visibilities_for_role(role: Role) -> list[str]:
    """Qué valores de metadata.visibility puede recuperar cada rol."""
    if role in (Role.ADMIN, Role.CREW):
        return ["public", "internal"]
    return ["public"]


class TokenPayload(BaseModel):
    sub: str
    display_name: str
    role: Role
    exp: int


class UserOut(BaseModel):
    id: int
    username: str
    display_name: str
    role: Role
    created_at: str


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=72)  # bcrypt no acepta más de 72 bytes
    role: Role = Role.CREW

    @field_validator("role")
    @classmethod
    def _role_must_be_assignable(cls, value: Role) -> Role:
        if value not in ASSIGNABLE_ROLES:
            raise ValueError(
                f"Rol no asignable: '{value.value}'. Debe ser uno de: "
                f"{[r.value for r in ASSIGNABLE_ROLES]}"
            )
        return value


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RetrievedChunk(BaseModel):
    doc_id: str
    source: str
    visibility: str
    text: str
    score: float = 0.0
    confidential: bool = False


class ChatRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    message: str


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sources: list[RetrievedChunk] = Field(default_factory=list)
    agent_used: str | None = None
    groundedness_score: float | None = None
    flagged: bool = False
    run_id: str
    total_tokens: int | None = None


class MonitoringEvent(BaseModel):
    run_id: str
    ts: float = Field(default_factory=time.time)
    username: str
    role: Role
    query: str
    agent_used: str | None = None
    latency_ms: float
    groundedness_score: float | None = None
    flagged: bool = False
    error: str | None = None
    retrieved_doc_ids: list[str] = Field(default_factory=list)
    used_confidential: bool = False
    total_tokens: int | None = None
