"""Nodo final: arma las fuentes citadas y la latencia total del run."""
from __future__ import annotations

import time

from orchestrator_app.state import GraphState


def respond_node(state: GraphState) -> dict:
    sources = [
        {
            "doc_id": doc.metadata.get("chunk_id", "unknown"),
            "source": doc.metadata.get("source", "desconocido"),
            "visibility": doc.metadata.get("visibility", "public"),
            "text": doc.page_content[:500],
            "score": doc.metadata.get("rerank_score", 0.0),
            "confidential": bool(doc.metadata.get("confidential", False)),
        }
        for doc in state.get("context_docs", [])
    ]
    latency_ms = (time.monotonic() - state["start_time"]) * 1000
    return {"sources": sources, "latency_ms": latency_ms}
