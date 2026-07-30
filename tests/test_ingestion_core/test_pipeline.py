from __future__ import annotations

from pathlib import Path

import openpyxl

from ingestion_core.pipeline import run_ingestion
from ingestion_core.vector_store import get_vector_store


def _write_sample_xlsx(path: Path, rows: list[list[str]]) -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Hoja1"
    for row in rows:
        sheet.append(row)
    workbook.save(path)


def _metadata_fn(path: Path) -> dict:
    return {"visibility": "internal" if "internal" in path.parts else "public"}


def test_run_ingestion_processes_new_files_and_creates_collection(tmp_path: Path, fake_embeddings):
    docs_root = tmp_path / "docs"
    (docs_root / "public").mkdir(parents=True)
    _write_sample_xlsx(docs_root / "public" / "productos.xlsx", [["SKU", "Nombre"], ["PRD-001", "Router X100"]])

    chroma_dir = str(tmp_path / "chroma")
    manifest_db = tmp_path / "manifest.db"

    result = run_ingestion(
        docs_root=docs_root,
        chroma_dir=chroma_dir,
        collection_name="test_collection",
        manifest_db_path=manifest_db,
        embeddings=fake_embeddings,
        metadata_fn=_metadata_fn,
        chunk_size=500,
        chunk_overlap=0,
    )

    assert len(result.processed) == 1
    assert result.skipped_unchanged == 0
    assert not result.errors

    store = get_vector_store(persist_dir=chroma_dir, collection_name="test_collection", embeddings=fake_embeddings)
    stored = store.get(include=["metadatas"])
    assert len(stored["ids"]) >= 1
    assert stored["metadatas"][0]["visibility"] == "public"


def test_run_ingestion_is_idempotent_when_nothing_changed(tmp_path: Path, fake_embeddings):
    docs_root = tmp_path / "docs"
    (docs_root / "public").mkdir(parents=True)
    _write_sample_xlsx(docs_root / "public" / "productos.xlsx", [["SKU"], ["PRD-001"]])

    chroma_dir = str(tmp_path / "chroma")
    manifest_db = tmp_path / "manifest.db"
    kwargs = dict(
        docs_root=docs_root,
        chroma_dir=chroma_dir,
        collection_name="test_collection",
        manifest_db_path=manifest_db,
        embeddings=fake_embeddings,
        metadata_fn=_metadata_fn,
        chunk_size=500,
        chunk_overlap=0,
    )

    first = run_ingestion(**kwargs)
    second = run_ingestion(**kwargs)

    assert len(first.processed) == 1
    assert second.processed == []
    assert second.skipped_unchanged == 1


def test_run_ingestion_removes_deleted_files_from_index(tmp_path: Path, fake_embeddings):
    docs_root = tmp_path / "docs"
    (docs_root / "public").mkdir(parents=True)
    file_path = docs_root / "public" / "productos.xlsx"
    _write_sample_xlsx(file_path, [["SKU"], ["PRD-001"]])

    chroma_dir = str(tmp_path / "chroma")
    manifest_db = tmp_path / "manifest.db"
    kwargs = dict(
        docs_root=docs_root,
        chroma_dir=chroma_dir,
        collection_name="test_collection",
        manifest_db_path=manifest_db,
        embeddings=fake_embeddings,
        metadata_fn=_metadata_fn,
        chunk_size=500,
        chunk_overlap=0,
    )
    run_ingestion(**kwargs)

    file_path.unlink()
    result = run_ingestion(**kwargs)

    assert len(result.removed) == 1
    store = get_vector_store(persist_dir=chroma_dir, collection_name="test_collection", embeddings=fake_embeddings)
    assert store.get(include=[])["ids"] == []
