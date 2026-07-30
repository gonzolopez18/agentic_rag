from __future__ import annotations

from pathlib import Path

from ingestion_core.manifest import IngestionManifest, compute_sha256


def test_compute_sha256_is_stable(tmp_path: Path):
    file_path = tmp_path / "a.txt"
    file_path.write_text("contenido de prueba")
    first = compute_sha256(file_path)
    second = compute_sha256(file_path)
    assert first == second
    assert len(first) == 64


def test_compute_sha256_changes_with_content(tmp_path: Path):
    file_path = tmp_path / "a.txt"
    file_path.write_text("v1")
    hash_v1 = compute_sha256(file_path)
    file_path.write_text("v2")
    hash_v2 = compute_sha256(file_path)
    assert hash_v1 != hash_v2


def test_manifest_upsert_and_get(tmp_path: Path):
    manifest = IngestionManifest(tmp_path / "manifest.db")
    assert manifest.get("foo.pdf") is None

    manifest.upsert("foo.pdf", "abc123", ["foo.pdf-0", "foo.pdf-1"])
    entry = manifest.get("foo.pdf")
    assert entry is not None
    assert entry.sha256 == "abc123"
    assert entry.chunk_ids == ["foo.pdf-0", "foo.pdf-1"]
    manifest.close()


def test_manifest_upsert_overwrites_previous_version(tmp_path: Path):
    manifest = IngestionManifest(tmp_path / "manifest.db")
    manifest.upsert("foo.pdf", "hash-v1", ["foo.pdf-0"])
    manifest.upsert("foo.pdf", "hash-v2", ["foo.pdf-0", "foo.pdf-1"])

    entry = manifest.get("foo.pdf")
    assert entry.sha256 == "hash-v2"
    assert entry.chunk_ids == ["foo.pdf-0", "foo.pdf-1"]
    manifest.close()


def test_manifest_remove_and_all_paths(tmp_path: Path):
    manifest = IngestionManifest(tmp_path / "manifest.db")
    manifest.upsert("a.pdf", "h1", [])
    manifest.upsert("b.pdf", "h2", [])
    assert manifest.all_paths() == {"a.pdf", "b.pdf"}

    manifest.remove("a.pdf")
    assert manifest.all_paths() == {"b.pdf"}
    assert manifest.get("a.pdf") is None
    manifest.close()
