"""Chunking de documentos con ids deterministas por versión de archivo."""
from __future__ import annotations

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


def split_documents(
    docs: list[Document],
    *,
    chunk_size: int,
    chunk_overlap: int,
    file_hash: str,
) -> list[Document]:
    """Divide documentos en chunks y les asigna un `chunk_id` estable.

    `file_hash` es el sha256 del archivo de origen (ya calculado por el
    manifest para detectar cambios): reutilizarlo como prefijo del id hace
    que, si el contenido del archivo cambia, los chunks resultantes tengan
    ids distintos a los anteriores automáticamente.
    """
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks = splitter.split_documents(docs)
    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_id"] = f"{file_hash}-{index}"
    return chunks
