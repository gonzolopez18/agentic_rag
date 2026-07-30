"""Embedding Service — único lugar del sistema donde se instancian modelos
de ML locales: el de embeddings y el cross-encoder de rerank. Todo lo demás
(ingesta pública/confidencial, retrieval y rerank del orquestador, búsqueda
del MCP confidencial) le habla a este servicio por HTTP en vez de cargar los
modelos cada uno — un solo lugar para cambiar de proveedor/modelo, y solo
esta imagen carga las dependencias pesadas (sentence-transformers/torch).
"""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import CrossEncoder

from common.logging_config import configure_logging
from common.settings import get_settings
from ingestion_core.vector_store import get_embeddings

settings = get_settings()
logger = configure_logging("embedding_service", settings.log_level)

embeddings = get_embeddings(
    settings.embeddings_provider,
    settings.embeddings_model,
    google_api_key=settings.google_api_key,
    openai_api_key=settings.openai_api_key,
)
logger.info(
    "Modelo de embeddings cargado: provider=%s model=%s", settings.embeddings_provider, settings.embeddings_model
)

cross_encoder = CrossEncoder(settings.cross_encoder_model)
logger.info("Cross-encoder de rerank cargado: %s", settings.cross_encoder_model)

app = FastAPI(title="Embedding Service")


class EmbedDocumentsRequest(BaseModel):
    texts: list[str]


class EmbedDocumentsResponse(BaseModel):
    embeddings: list[list[float]]


class EmbedQueryRequest(BaseModel):
    text: str


class EmbedQueryResponse(BaseModel):
    embedding: list[float]


class RerankRequest(BaseModel):
    query: str
    texts: list[str]


class RerankResponse(BaseModel):
    scores: list[float]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/embed_documents", response_model=EmbedDocumentsResponse)
def embed_documents(payload: EmbedDocumentsRequest) -> EmbedDocumentsResponse:
    vectors = embeddings.embed_documents(payload.texts)
    return EmbedDocumentsResponse(embeddings=vectors)


@app.post("/embed_query", response_model=EmbedQueryResponse)
def embed_query(payload: EmbedQueryRequest) -> EmbedQueryResponse:
    vector = embeddings.embed_query(payload.text)
    return EmbedQueryResponse(embedding=vector)


@app.post("/rerank", response_model=RerankResponse)
def rerank(payload: RerankRequest) -> RerankResponse:
    if not payload.texts:
        return RerankResponse(scores=[])
    pairs = [(payload.query, text) for text in payload.texts]
    scores = cross_encoder.predict(pairs)
    return RerankResponse(scores=[float(s) for s in scores])
