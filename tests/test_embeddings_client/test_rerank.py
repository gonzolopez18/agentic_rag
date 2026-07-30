from __future__ import annotations

import httpx

from embeddings_client.rerank import remote_rerank_scores


class _FakeResponse:
    def __init__(self, json_data: dict):
        self._json = json_data

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self._json


def test_remote_rerank_scores_calls_correct_endpoint(monkeypatch):
    captured: dict = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse({"scores": [0.9, 0.1]})

    monkeypatch.setattr(httpx, "post", fake_post)

    scores = remote_rerank_scores("http://embedding_service:8007", query="router", texts=["a", "b"])

    assert scores == [0.9, 0.1]
    assert captured["url"] == "http://embedding_service:8007/rerank"
    assert captured["json"] == {"query": "router", "texts": ["a", "b"]}


def test_remote_rerank_scores_empty_texts_skips_http_call(monkeypatch):
    def fake_post(*args, **kwargs):
        raise AssertionError("no debería llamar a la API con una lista vacía")

    monkeypatch.setattr(httpx, "post", fake_post)

    assert remote_rerank_scores("http://embedding_service:8007", query="x", texts=[]) == []
