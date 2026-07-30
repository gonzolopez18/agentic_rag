"""Almacenamiento de eventos de monitoreo (una fila por corrida del grafo)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from common.schemas import MonitoringEvent

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    ts REAL NOT NULL,
    username TEXT NOT NULL,
    role TEXT NOT NULL,
    query TEXT NOT NULL,
    agent_used TEXT,
    latency_ms REAL NOT NULL,
    groundedness_score REAL,
    flagged INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    retrieved_doc_ids TEXT NOT NULL DEFAULT '[]',
    used_confidential INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER
);
"""


class MonitoringDB:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(_SCHEMA)
        self._migrate()
        self._conn.commit()

    def _migrate(self) -> None:
        # Bases creadas antes de agregar `total_tokens` no tienen la columna
        # (CREATE TABLE IF NOT EXISTS no la agrega retroactivamente).
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(runs)")}
        if "total_tokens" not in columns:
            self._conn.execute("ALTER TABLE runs ADD COLUMN total_tokens INTEGER")

    def insert_event(self, event: MonitoringEvent) -> None:
        self._conn.execute(
            """
            INSERT INTO runs (run_id, ts, username, role, query, agent_used, latency_ms,
                               groundedness_score, flagged, error, retrieved_doc_ids, used_confidential,
                               total_tokens)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id) DO UPDATE SET
                agent_used = excluded.agent_used,
                latency_ms = excluded.latency_ms,
                groundedness_score = excluded.groundedness_score,
                flagged = excluded.flagged,
                error = excluded.error,
                retrieved_doc_ids = excluded.retrieved_doc_ids,
                used_confidential = excluded.used_confidential,
                total_tokens = excluded.total_tokens
            """,
            (
                event.run_id,
                event.ts,
                event.username,
                event.role.value,
                event.query,
                event.agent_used,
                event.latency_ms,
                event.groundedness_score,
                int(event.flagged),
                event.error,
                json.dumps(event.retrieved_doc_ids),
                int(event.used_confidential),
                event.total_tokens,
            ),
        )
        self._conn.commit()

    def list_runs(self, *, flagged_only: bool = False, limit: int = 100) -> list[sqlite3.Row]:
        query = "SELECT * FROM runs"
        params: list = []
        if flagged_only:
            query += " WHERE flagged = 1"
        query += " ORDER BY ts DESC LIMIT ?"
        params.append(limit)
        return self._conn.execute(query, params).fetchall()

    def stats_by_agent(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT COALESCE(agent_used, '(sin datos)') AS agent_used, COUNT(*) AS total "
            "FROM runs GROUP BY agent_used ORDER BY total DESC"
        ).fetchall()

    def error_count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM runs WHERE error IS NOT NULL").fetchone()[0]

    def total_tokens_sum(self) -> int:
        row = self._conn.execute("SELECT COALESCE(SUM(total_tokens), 0) FROM runs").fetchone()
        return int(row[0])
