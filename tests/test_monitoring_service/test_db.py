from __future__ import annotations

import sqlite3
from pathlib import Path

from common.schemas import MonitoringEvent, Role
from monitoring_app.db import MonitoringDB


def _event(run_id: str, *, total_tokens: int | None, flagged: bool = False, error: str | None = None) -> MonitoringEvent:
    return MonitoringEvent(
        run_id=run_id,
        username="ana",
        role=Role.ADMIN,
        query="hola",
        agent_used="google:gemini-flash-latest",
        latency_ms=123.0,
        flagged=flagged,
        error=error,
        total_tokens=total_tokens,
    )


def test_insert_and_list_runs_includes_total_tokens(tmp_path: Path):
    db = MonitoringDB(tmp_path / "monitoring.db")
    db.insert_event(_event("run-1", total_tokens=150))

    rows = db.list_runs()
    assert len(rows) == 1
    assert rows[0]["total_tokens"] == 150


def test_total_tokens_sum_ignores_missing_values(tmp_path: Path):
    db = MonitoringDB(tmp_path / "monitoring.db")
    db.insert_event(_event("run-1", total_tokens=100))
    db.insert_event(_event("run-2", total_tokens=50))
    db.insert_event(_event("run-3", total_tokens=None))  # ej. corrida que terminó en error antes de llamar al agente

    assert db.total_tokens_sum() == 150


def test_migrates_legacy_db_without_total_tokens_column(tmp_path: Path):
    db_path = tmp_path / "legacy.db"

    # Simula una base creada antes de agregar la columna `total_tokens`.
    legacy_conn = sqlite3.connect(db_path)
    legacy_conn.execute(
        """
        CREATE TABLE runs (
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
            used_confidential INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    legacy_conn.commit()
    legacy_conn.close()

    # No debería romper al abrir una base vieja, y la migración agrega la columna.
    db = MonitoringDB(db_path)
    db.insert_event(_event("run-1", total_tokens=42))
    assert db.total_tokens_sum() == 42
