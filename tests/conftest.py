from __future__ import annotations

import pytest
from langchain_core.embeddings import Embeddings


class FakeEmbeddings(Embeddings):
    """Embeddings determinísticas (hash del texto) — evita llamar a una API
    real de embeddings en los tests."""

    def _vector(self, text: str) -> list[float]:
        return [float((hash(text) >> shift) % 100) for shift in (0, 8, 16, 24)]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


@pytest.fixture
def fake_embeddings() -> FakeEmbeddings:
    return FakeEmbeddings()
