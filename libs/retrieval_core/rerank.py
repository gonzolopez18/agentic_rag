"""Rerank de candidatos: le pide los scores del cross-encoder a
`embedding_service` (único proceso con `sentence-transformers` cargado) en
vez de instalar el modelo acá — evita gastar tokens de LLM en esto y evita
duplicar la dependencia pesada en cada servicio que necesita rerankear."""
from __future__ import annotations

from langchain_core.documents import Document

from embeddings_client.rerank import remote_rerank_scores


def rerank(
    query: str,
    docs: list[Document],
    *,
    service_url: str,
    top_n: int = 5,
) -> list[Document]:
    if not docs:
        return []

    scores = remote_rerank_scores(service_url, query=query, texts=[doc.page_content for doc in docs])

    scored = sorted(zip(scores, docs), key=lambda pair: pair[0], reverse=True)
    top = []
    for score, doc in scored[:top_n]:
        doc.metadata["rerank_score"] = float(score)
        top.append(doc)
    return top
