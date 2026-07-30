"""Tests de integración del auth_service completo (FastAPI TestClient).

`get_settings()` está cacheado a nivel de proceso (`@lru_cache`) y varios
módulos lo llaman al importarse, así que para aislar cada test se limpia el
cache y se reimporta `auth_app.main` con variables de entorno frescas
apuntando a una DB temporal.
"""
from __future__ import annotations

import importlib
import sys

import pytest
from fastapi.testclient import TestClient

from common.settings import get_settings


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-value-long-enough-for-hmac")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_USER", "admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_DISPLAY_NAME", "Admin")
    monkeypatch.setenv("BOOTSTRAP_ADMIN_PASSWORD", "admin12345")
    monkeypatch.setenv("AUTH_DB_PATH", str(tmp_path / "auth.db"))
    get_settings.cache_clear()

    sys.modules.pop("auth_app.main", None)
    module = importlib.import_module("auth_app.main")

    with TestClient(module.app) as test_client:
        yield test_client

    get_settings.cache_clear()


def test_bootstrap_admin_can_login(client: TestClient):
    resp = client.post("/login", json={"username": "admin", "password": "admin12345"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["role"] == "admin"
    assert body["access_token"]


def test_login_with_wrong_password_fails(client: TestClient):
    resp = client.post("/login", json={"username": "admin", "password": "incorrecta"})
    assert resp.status_code == 401


def test_create_user_requires_admin_token(client: TestClient):
    resp = client.post(
        "/users",
        json={"username": "crew1", "display_name": "Crew", "password": "password123", "role": "crew"},
    )
    assert resp.status_code == 403


def test_admin_can_create_and_list_users(client: TestClient):
    login = client.post("/login", json={"username": "admin", "password": "admin12345"}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    resp = client.post(
        "/users",
        json={"username": "crew1", "display_name": "Crew Uno", "password": "password123", "role": "crew"},
        headers=headers,
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "crew"

    users = client.get("/users", headers=headers).json()
    assert {u["username"] for u in users} == {"admin", "crew1"}


def test_cannot_create_user_with_public_role(client: TestClient):
    login = client.post("/login", json={"username": "admin", "password": "admin12345"}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    resp = client.post(
        "/users",
        json={"username": "pub1", "display_name": "Publico", "password": "password123", "role": "public"},
        headers=headers,
    )
    assert resp.status_code == 422


def test_me_requires_valid_token(client: TestClient):
    assert client.get("/me").status_code == 401

    login = client.post("/login", json={"username": "admin", "password": "admin12345"}).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    me = client.get("/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "admin"
