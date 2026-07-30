"""Nodo de rerank: doble verificación de rol (defensa en profundidad) +
reordenamiento por relevancia real con el cross-encoder de embedding_service.
"""
from __future__ import annotations

from common.schemas import Role
from orchestrator_app.dependencies import settings
from orchestrator_app.state import GraphState
from retrieval_core.rerank import rerank
from retrieval_core.role_filter import filter_by_role


def rerank_node(state: GraphState) -> dict:
    role: Role = state["role"]

    # Colección pública: ya viene filtrada por Chroma `where` + BM25 post-filtro,
    # pero se revalida acá por las dudas (defensa en profundidad).
    public_candidates = filter_by_role(state.get("retrieved_docs", []), role)

    # Colección confidencial: ya viene filtrada por el MCP server (que verifica
    # el JWT de forma independiente); se revalida `min_role` igual, sin confiar
    # ciegamente en lo que devolvió una llamada de red.
    confidential_candidates = [
        doc
        for doc in state.get("confidential_docs", [])
        if role.at_least(Role(doc.metadata.get("min_role", Role.ADMIN.value)))
    ]

    candidates = public_candidates + confidential_candidates
    top = rerank(
        state["query"],
        candidates,
        service_url=settings.embedding_service_url,
        top_n=settings.rerank_top_n,
    )
    return {"context_docs": top}
