from __future__ import annotations

import httpx

from embeddings_client.client import RemoteEmbeddings


class _FakeResponse:
    def __init__(self, json_data: dict):
        self._json = json_data

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self._json


def test_embed_documents_calls_correct_endpoint(monkeypatch):
    captured: dict = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse({"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    monkeypatch.setattr(httpx, "post", fake_post)

    client = RemoteEmbeddings("http://embedding_service:8007")
    result = client.embed_documents(["hola", "chau"])

    assert result == [[0.1, 0.2], [0.3, 0.4]]
    assert captured["url"] == "http://embedding_service:8007/embed_documents"
    assert captured["json"] == {"texts": ["hola", "chau"]}


def test_embed_documents_empty_list_skips_http_call(monkeypatch):
    def fake_post(*args, **kwargs):
        raise AssertionError("no debería llamar a la API con una lista vacía")

    monkeypatch.setattr(httpx, "post", fake_post)

    client = RemoteEmbeddings("http://embedding_service:8007")
    assert client.embed_documents([]) == []


def test_embed_query_calls_correct_endpoint_and_strips_trailing_slash(monkeypatch):
    captured: dict = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse({"embedding": [0.5, 0.6]})

    monkeypatch.setattr(httpx, "post", fake_post)

    client = RemoteEmbeddings("http://embedding_service:8007/")
    result = client.embed_query("hola")

    assert result == [0.5, 0.6]
    assert captured["url"] == "http://embedding_service:8007/embed_query"
    assert captured["json"] == {"text": "hola"}
