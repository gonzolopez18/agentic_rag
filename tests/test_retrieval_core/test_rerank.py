from __future__ import annotations

from langchain_core.documents import Document

from retrieval_core import rerank as rerank_module


def _fake_scores_by_router_count(service_url, *, query, texts, timeout=60.0):
    return [text.lower().count("router") for text in texts]


def test_rerank_orders_by_score_and_respects_top_n(monkeypatch):
    monkeypatch.setattr(rerank_module, "remote_rerank_scores", _fake_scores_by_router_count)

    docs = [
        Document(page_content="switch de 24 puertos"),
        Document(page_content="router router router de alto rendimiento"),
        Document(page_content="router básico"),
    ]

    result = rerank_module.rerank("router", docs, service_url="http://fake:8007", top_n=2)

    assert len(result) == 2
    assert result[0].page_content.startswith("router router router")
    assert result[0].metadata["rerank_score"] == 3
    assert result[1].metadata["rerank_score"] == 1


def test_rerank_empty_docs_returns_empty_without_calling_service(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("no debería llamar al servicio con lista vacía")

    monkeypatch.setattr(rerank_module, "remote_rerank_scores", fail_if_called)
    assert rerank_module.rerank("query", [], service_url="http://fake:8007", top_n=5) == []
