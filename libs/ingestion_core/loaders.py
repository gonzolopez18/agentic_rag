"""Loaders de documentos por extensión.

Se evita a propósito la dependencia `unstructured` (pesada, requiere
binarios de sistema como libmagic/poppler) usando loaders livianos:
pypdf/docx2txt para PDF/Word (via langchain-community) y un loader propio
con openpyxl para Excel.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from langchain_community.document_loaders import Docx2txtLoader, PyPDFLoader
from langchain_core.documents import Document


def _load_pdf(path: Path) -> list[Document]:
    return PyPDFLoader(str(path)).load()


def _load_docx(path: Path) -> list[Document]:
    return Docx2txtLoader(str(path)).load()


def _load_xlsx(path: Path) -> list[Document]:
    import openpyxl

    workbook = openpyxl.load_workbook(path, data_only=True, read_only=True)
    documents: list[Document] = []
    for sheet in workbook.worksheets:
        lines: list[str] = []
        for row in sheet.iter_rows(values_only=True):
            cells = [str(cell) for cell in row if cell is not None]
            if cells:
                lines.append(" | ".join(cells))
        if not lines:
            continue
        documents.append(
            Document(page_content="\n".join(lines), metadata={"sheet": sheet.title})
        )
    workbook.close()
    return documents


_LOADERS: dict[str, Callable[[Path], list[Document]]] = {
    ".pdf": _load_pdf,
    ".docx": _load_docx,
    ".xlsx": _load_xlsx,
    ".xls": _load_xlsx,
}

SUPPORTED_EXTENSIONS: tuple[str, ...] = tuple(_LOADERS)


def load_document(path: Path) -> list[Document]:
    """Carga un documento y le agrega metadata de origen (nombre + ruta)."""
    loader = _LOADERS.get(path.suffix.lower())
    if loader is None:
        raise ValueError(f"Extensión no soportada: '{path.suffix}' ({path})")

    docs = loader(path)
    for doc in docs:
        doc.metadata["source"] = path.name
        doc.metadata["source_path"] = str(path)
    return docs
