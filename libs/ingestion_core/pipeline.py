"""Pipeline de ingesta incremental: escanea una carpeta, detecta qué archivos
son nuevos o cambiaron desde la última corrida (via el manifest), los
procesa (carga -> chunking -> embeddings -> upsert en Chroma) y limpia del
índice los archivos que ya no están en disco.

Reutilizado tanto por la ingesta pública como por la confidencial: lo único
que cambia entre ambas es la carpeta de origen, la colección de destino y la
función `metadata_fn` que decide qué metadata de control de acceso llevar
cada chunk (visibility para pública, min_role para confidencial).
"""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.embeddings import Embeddings

from ingestion_core.chunking import split_documents
from ingestion_core.loaders import SUPPORTED_EXTENSIONS, load_document
from ingestion_core.manifest import IngestionManifest, compute_sha256
from ingestion_core.vector_store import get_vector_store

logger = logging.getLogger("ingestion_core.pipeline")


@dataclass
class IngestionResult:
    processed: list[str] = field(default_factory=list)
    skipped_unchanged: int = 0
    removed: list[str] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


def _scan_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(
        p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def run_ingestion(
    *,
    docs_root: Path,
    chroma_dir: str,
    collection_name: str,
    manifest_db_path: Path,
    embeddings: Embeddings,
    metadata_fn: Callable[[Path], dict],
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> IngestionResult:
    result = IngestionResult()
    manifest = IngestionManifest(manifest_db_path)
    store = get_vector_store(persist_dir=chroma_dir, collection_name=collection_name, embeddings=embeddings)

    found_files = _scan_files(docs_root)
    found_paths = {str(p) for p in found_files}

    # Archivos que estaban en el manifest pero ya no existen en disco -> se quitan del índice.
    for stale_path in manifest.all_paths() - found_paths:
        entry = manifest.get(stale_path)
        if entry and entry.chunk_ids:
            store.delete(ids=entry.chunk_ids)
        manifest.remove(stale_path)
        result.removed.append(stale_path)
        logger.info("Eliminado del índice (ya no existe en disco): %s", stale_path)

    for path in found_files:
        try:
            file_hash = compute_sha256(path)
            existing = manifest.get(str(path))
            if existing and existing.sha256 == file_hash:
                result.skipped_unchanged += 1
                continue

            if existing and existing.chunk_ids:
                store.delete(ids=existing.chunk_ids)

            raw_docs = load_document(path)
            extra_metadata = metadata_fn(path)
            for doc in raw_docs:
                doc.metadata.update(extra_metadata)

            chunks = split_documents(
                raw_docs, chunk_size=chunk_size, chunk_overlap=chunk_overlap, file_hash=file_hash
            )
            if not chunks:
                logger.warning("Documento sin contenido extraíble: %s", path)
                manifest.upsert(str(path), file_hash, [])
                continue

            chunk_ids = [chunk.metadata["chunk_id"] for chunk in chunks]
            store.add_documents(chunks, ids=chunk_ids)
            manifest.upsert(str(path), file_hash, chunk_ids)
            result.processed.append(str(path))
            logger.info("Procesado: %s (%d chunks)", path, len(chunks))
        except Exception as exc:  # noqa: BLE001 - se reporta y se sigue con el resto de archivos
            logger.exception("Error procesando %s", path)
            result.errors[str(path)] = str(exc)

    manifest.close()
    return result
