"""Cliente hacia el endpoint de rerank de `embedding_service` — es el mismo
proceso que sirve los embeddings, y ahora también el único con el
cross-encoder cargado (evita instalar `sentence-transformers`/`torch` por
segunda vez en `agent_orchestrator_service`)."""
from __future__ import annotations

import httpx


def remote_rerank_scores(
    service_url: str, *, query: str, texts: list[str], timeout: float = 60.0
) -> list[float]:
    if not texts:
        return []
    resp = httpx.post(
        f"{service_url.rstrip('/')}/rerank",
        json={"query": query, "texts": texts},
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["scores"]
