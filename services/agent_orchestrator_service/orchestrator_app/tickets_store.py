"""Persistencia mínima para la acción `create_support_ticket` (demuestra que
el agente puede ejecutar acciones con efecto, no solo responder preguntas)."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    subject TEXT NOT NULL,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


class TicketStore:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def create(self, *, username: str, subject: str, description: str) -> int:
        cursor = self._conn.execute(
            "INSERT INTO tickets (username, subject, description, created_at) VALUES (?, ?, ?, ?)",
            (username, subject, description, time.strftime("%Y-%m-%dT%H:%M:%S")),
        )
        self._conn.commit()
        return cursor.lastrowid

    def list_recent(self, limit: int = 10) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM tickets ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
