"""Búsqueda híbrida: BM25 (keyword) + Chroma (semántico), combinados con
Reciprocal Rank Fusion vía `EnsembleRetriever` de LangChain — se reutiliza el
componente ya provisto por el framework en vez de reimplementar RRF.

Ambos sub-retrievers quedan acotados a las visibilidades que el rol puede
ver: Chroma vía filtro nativo `where`, BM25 vía post-filtro (no soporta
`where`), reconstruyendo su corpus solo con los documentos permitidos.
"""
from __future__ import annotations

import time

# EnsembleRetriever vivía en `langchain.retrievers` hasta LangChain 0.x; en la
# v1 el paquete `langchain` se redujo al núcleo de agentes y esto se movió a
# `langchain_classic`.
from langchain_classic.retrievers import EnsembleRetriever
from langchain_chroma import Chroma
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from common.schemas import Role, visibilities_for_role
from retrieval_core.role_filter import filter_by_role

_CACHE_TTL_SECONDS = 300
_corpus_cache: dict[str, tuple[float, list[Document]]] = {}


def _load_corpus(store: Chroma) -> list[Document]:
    raw = store.get(include=["documents", "metadatas"])
    docs: list[Document] = []
    for text, metadata, doc_id in zip(raw["documents"], raw["metadatas"], raw["ids"]):
        meta = dict(metadata or {})
        meta.setdefault("chunk_id", doc_id)
        docs.append(Document(page_content=text, metadata=meta))
    return docs


def _load_corpus_cached(store: Chroma, collection_name: str) -> list[Document]:
    """Cachea el corpus completo por unos minutos: reconstruir BM25 desde
    toda la colección en cada mensaje de chat sería costoso a escala. Para
    invalidar antes (p. ej. justo después de un /reindex) se puede llamar a
    `invalidate_cache`.
    """
    now = time.monotonic()
    cached = _corpus_cache.get(collection_name)
    if cached and now - cached[0] < _CACHE_TTL_SECONDS:
        return cached[1]
    docs = _load_corpus(store)
    _corpus_cache[collection_name] = (now, docs)
    return docs


def invalidate_cache(collection_name: str | None = None) -> None:
    if collection_name is None:
        _corpus_cache.clear()
    else:
        _corpus_cache.pop(collection_name, None)


def build_hybrid_retriever(
    store: Chroma,
    *,
    collection_name: str,
    role: Role,
    top_k: int = 8,
    bm25_weight: float = 0.4,
    vector_weight: float = 0.6,
) -> EnsembleRetriever | None:
    allowed = visibilities_for_role(role)

    corpus = filter_by_role(_load_corpus_cached(store, collection_name), role)
    if not corpus:
        return None

    bm25 = BM25Retriever.from_documents(corpus)
    bm25.k = top_k

    vector_retriever = store.as_retriever(
        search_kwargs={"k": top_k, "filter": {"visibility": {"$in": allowed}}}
    )

    return EnsembleRetriever(
        retrievers=[bm25, vector_retriever],
        weights=[bm25_weight, vector_weight],
    )
