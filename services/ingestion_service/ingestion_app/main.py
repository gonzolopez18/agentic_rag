"""Ingestion Service — procesa tanto `data/docs/{public,internal}` (hacia la
colección pública de Chroma) como `data/confidential_docs/{crew,admin}`
(hacia la colección confidencial, separada). Comparten el mismo pipeline
([`ingestion_core.pipeline.run_ingestion`](../../../libs/ingestion_core/pipeline.py))
y solo difieren en carpeta de origen/destino y en qué metadata de control de
acceso le ponen a cada chunk.

Unificar ambos en un solo proceso es una simplificación operativa: el límite
de seguridad que importa (quién puede *servir* datos confidenciales a un
usuario) no depende de esto — lo sigue garantizando `confidential_mcp_server`,
que es el único que expone lectura confidencial y verifica el JWT. Este
servicio es la etapa de *carga* (batch, la dispara un admin), no de lectura.

Corre ambas ingestas al arrancar (crea las bases vectoriales si no existen y
detecta documentos nuevos/modificados) y expone `POST /reindex/public` y
`POST /reindex/confidential` (admin-only) para relanzarlas bajo demanda.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI

from common.fastapi_auth import get_role_dependency
from common.logging_config import configure_logging
from common.schemas import Role
from common.settings import get_settings
from embeddings_client.client import RemoteEmbeddings
from ingestion_core.pipeline import run_ingestion

settings = get_settings()
logger = configure_logging("ingestion_service", settings.log_level)

PUBLIC_COLLECTION_NAME = "public_products"
CONFIDENTIAL_COLLECTION_NAME = "confidential_products"
CONFIDENTIAL_MANIFEST_DB = Path(settings.manifest_db_path).with_name("manifest_confidential.db")

require_admin = get_role_dependency(settings, Role.ADMIN)
embeddings = RemoteEmbeddings(settings.embedding_service_url)


def _visibility_metadata(path: Path) -> dict:
    """`data/docs/internal/**` -> visibility=internal, todo el resto -> public."""
    parts = {p.lower() for p in path.parts}
    visibility = "internal" if "internal" in parts else "public"
    return {"visibility": visibility, "confidential": False}


def _min_role_metadata(path: Path) -> dict:
    """`data/confidential_docs/admin/**` -> min_role=admin, resto -> min_role=crew."""
    parts = {p.lower() for p in path.parts}
    min_role = "admin" if "admin" in parts else "crew"
    return {"min_role": min_role, "confidential": True, "visibility": "confidential"}


def _result_to_dict(result) -> dict:
    return {
        "processed": result.processed,
        "skipped_unchanged": result.skipped_unchanged,
        "removed": result.removed,
        "errors": result.errors,
    }


def run_public_ingestion() -> dict:
    result = run_ingestion(
        docs_root=Path(settings.public_docs_dir),
        chroma_dir=settings.chroma_public_dir,
        collection_name=PUBLIC_COLLECTION_NAME,
        manifest_db_path=Path(settings.manifest_db_path),
        embeddings=embeddings,
        metadata_fn=_visibility_metadata,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    logger.info(
        "Ingesta pública: %d procesados, %d sin cambios, %d eliminados, %d errores",
        len(result.processed),
        result.skipped_unchanged,
        len(result.removed),
        len(result.errors),
    )
    return _result_to_dict(result)


def run_confidential_ingestion() -> dict:
    result = run_ingestion(
        docs_root=Path(settings.confidential_docs_dir),
        chroma_dir=settings.chroma_confidential_dir,
        collection_name=CONFIDENTIAL_COLLECTION_NAME,
        manifest_db_path=CONFIDENTIAL_MANIFEST_DB,
        embeddings=embeddings,
        metadata_fn=_min_role_metadata,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    logger.info(
        "Ingesta confidencial: %d procesados, %d sin cambios, %d eliminados, %d errores",
        len(result.processed),
        result.skipped_unchanged,
        len(result.removed),
        len(result.errors),
    )
    return _result_to_dict(result)


def _run_both() -> None:
    run_public_ingestion()
    run_confidential_ingestion()


_scheduler: BackgroundScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    _run_both()
    if settings.reindex_interval_minutes > 0:
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(_run_both, "interval", minutes=settings.reindex_interval_minutes)
        _scheduler.start()
        logger.info("Reindexado automático cada %d minutos", settings.reindex_interval_minutes)
    yield
    if _scheduler:
        _scheduler.shutdown()


app = FastAPI(title="Ingestion Service", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/reindex/public")
def reindex_public(_: Role = Depends(require_admin)) -> dict:
    return run_public_ingestion()


@app.post("/reindex/confidential")
def reindex_confidential(_: Role = Depends(require_admin)) -> dict:
    return run_confidential_ingestion()
