"""Cliente HTTP delgado hacia los microservicios backend. Deliberadamente no
atrapa excepciones: cada página decide cómo mostrar el error al usuario."""
from __future__ import annotations

import httpx

from common.schemas import (
    ChatRequest,
    ChatResponse,
    LoginRequest,
    LoginResponse,
    UserCreate,
    UserOut,
)
from common.settings import get_settings

settings = get_settings()


def _auth_headers(token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"} if token else {}


def login(username: str, password: str) -> LoginResponse:
    resp = httpx.post(
        f"{settings.auth_service_url}/login",
        json=LoginRequest(username=username, password=password).model_dump(),
        timeout=10,
    )
    resp.raise_for_status()
    return LoginResponse(**resp.json())


def create_user(token: str, payload: UserCreate) -> UserOut:
    resp = httpx.post(
        f"{settings.auth_service_url}/users",
        json=payload.model_dump(mode="json"),
        headers=_auth_headers(token),
        timeout=10,
    )
    resp.raise_for_status()
    return UserOut(**resp.json())


def list_users(token: str) -> list[UserOut]:
    resp = httpx.get(f"{settings.auth_service_url}/users", headers=_auth_headers(token), timeout=10)
    resp.raise_for_status()
    return [UserOut(**row) for row in resp.json()]


def send_chat(token: str | None, session_id: str, message: str) -> ChatResponse:
    resp = httpx.post(
        f"{settings.orchestrator_service_url}/chat",
        json=ChatRequest(session_id=session_id, message=message).model_dump(),
        headers=_auth_headers(token),
        timeout=60,
    )
    resp.raise_for_status()
    return ChatResponse(**resp.json())


def list_runs(token: str, *, flagged_only: bool = False, limit: int = 100) -> list[dict]:
    resp = httpx.get(
        f"{settings.monitoring_service_url}/runs",
        params={"flagged_only": flagged_only, "limit": limit},
        headers=_auth_headers(token),
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def stats_by_agent(token: str) -> list[dict]:
    resp = httpx.get(
        f"{settings.monitoring_service_url}/stats/agents", headers=_auth_headers(token), timeout=10
    )
    resp.raise_for_status()
    return resp.json()


def stats_tokens(token: str) -> dict:
    resp = httpx.get(
        f"{settings.monitoring_service_url}/stats/tokens", headers=_auth_headers(token), timeout=10
    )
    resp.raise_for_status()
    return resp.json()


def reindex_public(token: str) -> dict:
    resp = httpx.post(
        f"{settings.ingestion_service_url}/reindex/public", headers=_auth_headers(token), timeout=120
    )
    resp.raise_for_status()
    return resp.json()


def reindex_confidential(token: str) -> dict:
    resp = httpx.post(
        f"{settings.ingestion_service_url}/reindex/confidential",
        headers=_auth_headers(token),
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()
