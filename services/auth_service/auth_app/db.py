"""Almacenamiento de usuarios en SQLite.

Un esquema de una sola tabla no justifica un ORM: sqlite3 de la librería
estándar alcanza y evita una dependencia extra.
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from common.schemas import Role

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class UserDB:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def get_by_username(self, username: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

    def get_by_id(self, user_id: int) -> sqlite3.Row | None:
        return self._conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    def create_user(
        self, *, username: str, display_name: str, password_hash: str, role: Role
    ) -> sqlite3.Row:
        cursor = self._conn.execute(
            """
            INSERT INTO users (username, display_name, password_hash, role, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, display_name, password_hash, role.value, time.strftime("%Y-%m-%dT%H:%M:%S")),
        )
        self._conn.commit()
        row = self.get_by_id(cursor.lastrowid)
        assert row is not None
        return row

    def list_users(self) -> list[sqlite3.Row]:
        return self._conn.execute("SELECT * FROM users ORDER BY created_at").fetchall()

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
