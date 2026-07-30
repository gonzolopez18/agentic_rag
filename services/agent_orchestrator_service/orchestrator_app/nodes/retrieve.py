"""Nodo de recuperación híbrida sobre la colección pública."""
from __future__ import annotations

import logging

from orchestrator_app.dependencies import PUBLIC_COLLECTION_NAME, get_public_store, settings
from orchestrator_app.state import GraphState
from retrieval_core.hybrid import build_hybrid_retriever

logger = logging.getLogger("agent_orchestrator_service.retrieve")


def hybrid_retrieve_node(state: GraphState) -> dict:
    if not state.get("needs_retrieval"):
        return {"retrieved_docs": []}

    store = get_public_store()
    retriever = build_hybrid_retriever(
        store,
        collection_name=PUBLIC_COLLECTION_NAME,
        role=state["role"],
        top_k=settings.hybrid_top_k,
        bm25_weight=settings.hybrid_bm25_weight,
        vector_weight=settings.hybrid_vector_weight,
    )
    if retriever is None:
        return {"retrieved_docs": []}

    docs = retriever.invoke(state["query"])
    logger.info("Retrieval híbrido: %d candidatos (rol=%s)", len(docs), state["role"].value)
    return {"retrieved_docs": docs}
