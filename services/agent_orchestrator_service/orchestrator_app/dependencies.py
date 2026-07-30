"""Singletons compartidos por los nodos del grafo (store vectorial público,
agente con fallback) — se instancian una sola vez por proceso."""
from __future__ import annotations

from functools import lru_cache

from langchain_chroma import Chroma

from agents_core.fallback import FallbackChatAgent, build_fallback_agent
from common.settings import get_settings
from embeddings_client.client import RemoteEmbeddings
from ingestion_core.vector_store import get_vector_store

settings = get_settings()

PUBLIC_COLLECTION_NAME = "public_products"


@lru_cache
def get_public_store() -> Chroma:
    # El modelo de embeddings no vive acá: se le pide a embedding_service por
    # HTTP (tiene que ser el mismo que usó la ingesta para que la búsqueda
    # semántica tenga sentido).
    embeddings = RemoteEmbeddings(settings.embedding_service_url)
    return get_vector_store(
        persist_dir=settings.chroma_public_dir,
        collection_name=PUBLIC_COLLECTION_NAME,
        embeddings=embeddings,
    )


@lru_cache
def get_agent() -> FallbackChatAgent:
    return build_fallback_agent()
