"""Tracking de qué archivos ya fueron procesados (y con qué hash), para que
la ingesta sea incremental: solo se reprocesan archivos nuevos o modificados.
"""
from __future__ import annotations

import hashlib
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS manifest (
    file_path TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    processed_at REAL NOT NULL,
    chunk_ids TEXT NOT NULL
);
"""


@dataclass
class ManifestEntry:
    file_path: str
    sha256: str
    processed_at: float
    chunk_ids: list[str]


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


class IngestionManifest:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def get(self, file_path: str) -> ManifestEntry | None:
        row = self._conn.execute(
            "SELECT file_path, sha256, processed_at, chunk_ids FROM manifest WHERE file_path = ?",
            (file_path,),
        ).fetchone()
        if row is None:
            return None
        chunk_ids = row[3].split(",") if row[3] else []
        return ManifestEntry(row[0], row[1], row[2], chunk_ids)

    def upsert(self, file_path: str, sha256: str, chunk_ids: list[str]) -> None:
        self._conn.execute(
            """
            INSERT INTO manifest (file_path, sha256, processed_at, chunk_ids)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
                sha256 = excluded.sha256,
                processed_at = excluded.processed_at,
                chunk_ids = excluded.chunk_ids
            """,
            (file_path, sha256, time.time(), ",".join(chunk_ids)),
        )
        self._conn.commit()

    def remove(self, file_path: str) -> None:
        self._conn.execute("DELETE FROM manifest WHERE file_path = ?", (file_path,))
        self._conn.commit()

    def all_paths(self) -> set[str]:
        rows = self._conn.execute("SELECT file_path FROM manifest").fetchall()
        return {row[0] for row in rows}
