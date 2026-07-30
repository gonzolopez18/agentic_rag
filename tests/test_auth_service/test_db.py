from __future__ import annotations

from pathlib import Path

from auth_app.db import UserDB
from common.schemas import Role


def test_create_and_get_user(tmp_path: Path):
    db = UserDB(tmp_path / "auth.db")
    assert db.count() == 0

    row = db.create_user(username="ana", display_name="Ana Admin", password_hash="hashed", role=Role.ADMIN)
    assert row["username"] == "ana"
    assert db.count() == 1

    fetched = db.get_by_username("ana")
    assert fetched is not None
    assert fetched["role"] == "admin"

    assert db.get_by_username("no-existe") is None


def test_list_users_ordered_by_creation(tmp_path: Path):
    db = UserDB(tmp_path / "auth.db")
    db.create_user(username="uno", display_name="Uno", password_hash="h", role=Role.CREW)
    db.create_user(username="dos", display_name="Dos", password_hash="h", role=Role.ADMIN)

    users = db.list_users()
    assert [u["username"] for u in users] == ["uno", "dos"]
