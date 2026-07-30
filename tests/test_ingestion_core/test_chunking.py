from __future__ import annotations

from langchain_core.documents import Document

from ingestion_core.chunking import split_documents


def test_split_documents_assigns_stable_chunk_ids():
    long_text = "Lorem ipsum dolor sit amet. " * 100
    docs = [Document(page_content=long_text, metadata={"source": "a.pdf"})]

    chunks = split_documents(docs, chunk_size=200, chunk_overlap=20, file_hash="abc123")

    assert len(chunks) > 1
    for index, chunk in enumerate(chunks):
        assert chunk.metadata["chunk_id"] == f"abc123-{index}"
        # La metadata original del documento se preserva.
        assert chunk.metadata["source"] == "a.pdf"


def test_split_documents_empty_input():
    assert split_documents([], chunk_size=200, chunk_overlap=20, file_hash="abc123") == []
