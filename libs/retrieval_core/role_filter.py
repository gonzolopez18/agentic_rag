"""Filtro de documentos por rol — se usa tanto al armar el retriever BM25
(que no soporta filtros de metadata nativos) como como segunda verificación
en el nodo de rerank (defensa en profundidad)."""
from __future__ import annotations

from langchain_core.documents import Document

from common.schemas import Role, visibilities_for_role


def filter_by_role(docs: list[Document], role: Role) -> list[Document]:
    allowed = set(visibilities_for_role(role))
    return [doc for doc in docs if doc.metadata.get("visibility") in allowed]
