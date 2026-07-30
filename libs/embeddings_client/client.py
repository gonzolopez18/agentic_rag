"""Cliente liviano hacia `embedding_service` — implementa la interfaz
`Embeddings` de LangChain pero delega el cómputo real a ese servicio via
HTTP. Así, `ingestion_service`, `confidential_mcp_server` y
`agent_orchestrator_service` no necesitan cargar ningún modelo de embeddings
(ni sus dependencias pesadas): el modelo vive en un solo lugar del sistema.
"""
from __future__ import annotations

import httpx
from langchain_core.embeddings import Embeddings


class RemoteEmbeddings(Embeddings):
    def __init__(self, service_url: str, *, timeout: float = 60.0):
        self._service_url = service_url.rstrip("/")
        self._timeout = timeout

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        resp = httpx.post(
            f"{self._service_url}/embed_documents", json={"texts": texts}, timeout=self._timeout
        )
        resp.raise_for_status()
        return resp.json()["embeddings"]

    def embed_query(self, text: str) -> list[float]:
        resp = httpx.post(
            f"{self._service_url}/embed_query", json={"text": text}, timeout=self._timeout
        )
        resp.raise_for_status()
        return resp.json()["embedding"]
