from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from common.schemas import Role
from ingestion_core.vector_store import get_vector_store
from retrieval_core.hybrid import build_hybrid_retriever, invalidate_cache


def _seed_store(tmp_path: Path, embeddings, collection_name: str):
    store = get_vector_store(
        persist_dir=str(tmp_path / "chroma"), collection_name=collection_name, embeddings=embeddings
    )
    docs = [
        Document(
            page_content="Router empresarial X100, alto rendimiento",
            metadata={"visibility": "public", "source": "ficha1.pdf", "chunk_id": "c1"},
        ),
        Document(
            page_content="Condiciones de descuento interno para distribuidores",
            metadata={"visibility": "internal", "source": "ficha2.pdf", "chunk_id": "c2"},
        ),
    ]
    store.add_documents(docs, ids=["c1", "c2"])
    return store


def test_public_role_never_gets_internal_docs(tmp_path, fake_embeddings):
    invalidate_cache()
    store = _seed_store(tmp_path, fake_embeddings, "hybrid_public")
    retriever = build_hybrid_retriever(store, collection_name="hybrid_public", role=Role.PUBLIC, top_k=5)
    assert retriever is not None

    results = retriever.invoke("descuento interno")
    assert all(doc.metadata["visibility"] == "public" for doc in results)


def test_crew_role_can_retrieve_internal_docs(tmp_path, fake_embeddings):
    invalidate_cache()
    store = _seed_store(tmp_path, fake_embeddings, "hybrid_crew")
    retriever = build_hybrid_retriever(store, collection_name="hybrid_crew", role=Role.CREW, top_k=5)
    assert retriever is not None

    results = retriever.invoke("descuento interno para distribuidores")
    visibilities = {doc.metadata["visibility"] for doc in results}
    assert "internal" in visibilities


def test_build_hybrid_retriever_returns_none_when_nothing_visible(tmp_path, fake_embeddings):
    invalidate_cache()
    store = get_vector_store(
        persist_dir=str(tmp_path / "chroma_empty"), collection_name="hybrid_empty", embeddings=fake_embeddings
    )
    store.add_documents(
        [Document(page_content="solo interno", metadata={"visibility": "internal", "chunk_id": "x1"})],
        ids=["x1"],
    )

    retriever = build_hybrid_retriever(store, collection_name="hybrid_empty", role=Role.PUBLIC, top_k=5)
    assert retriever is None
