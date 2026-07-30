"""Tests de embedding_service con modelos fake — evita descargar un modelo
real de HuggingFace/sentence-transformers en cada corrida de la suite."""
from __future__ import annotations

import importlib
import sys

import pytest
import sentence_transformers
from fastapi.testclient import TestClient


class _FakeEmbeddings:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[float(len(t))] for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return [float(len(text))]


class _FakeCrossEncoder:
    def __init__(self, model_name: str):
        self.model_name = model_name

    def predict(self, pairs):
        return [float(len(text)) for _, text in pairs]


@pytest.fixture
def client(monkeypatch):
    import ingestion_core.vector_store as vector_store_module

    monkeypatch.setattr(vector_store_module, "get_embeddings", lambda *a, **k: _FakeEmbeddings())
    monkeypatch.setattr(sentence_transformers, "CrossEncoder", _FakeCrossEncoder)

    sys.modules.pop("embedding_app.main", None)
    module = importlib.import_module("embedding_app.main")
    return TestClient(module.app)


def test_health(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}


def test_embed_documents_endpoint(client: TestClient):
    resp = client.post("/embed_documents", json={"texts": ["hola", "mundo!"]})
    assert resp.status_code == 200
    assert resp.json() == {"embeddings": [[4.0], [6.0]]}


def test_embed_query_endpoint(client: TestClient):
    resp = client.post("/embed_query", json={"text": "hola"})
    assert resp.status_code == 200
    assert resp.json() == {"embedding": [4.0]}


def test_rerank_endpoint(client: TestClient):
    resp = client.post("/rerank", json={"query": "q", "texts": ["ab", "abcd"]})
    assert resp.status_code == 200
    assert resp.json() == {"scores": [2.0, 4.0]}


def test_rerank_endpoint_empty_texts(client: TestClient):
    resp = client.post("/rerank", json={"query": "q", "texts": []})
    assert resp.status_code == 200
    assert resp.json() == {"scores": []}
