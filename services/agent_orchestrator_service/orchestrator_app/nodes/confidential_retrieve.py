"""Nodo condicional: si el router marcó `needs_confidential`, consulta el
MCP confidencial. Es la única forma en que el orquestador toca datos
confidenciales — nunca tiene acceso directo a esa base de datos.
"""
from __future__ import annotations

import logging

from orchestrator_app.dependencies import settings
from orchestrator_app.state import GraphState
from mcp_client.client import search_confidential

logger = logging.getLogger("agent_orchestrator_service.confidential_retrieve")


async def confidential_retrieve_node(state: GraphState) -> dict:
    if not state.get("needs_confidential"):
        return {"confidential_docs": []}

    docs = await search_confidential(
        server_url=settings.confidential_mcp_url,
        query=state["query"],
        auth_token=state.get("jwt_token"),
        top_k=settings.rerank_top_n,
    )
    logger.info("Retrieval confidencial: %d candidatos", len(docs))
    return {"confidential_docs": docs}
