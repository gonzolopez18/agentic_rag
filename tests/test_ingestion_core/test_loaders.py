from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest

from ingestion_core.loaders import SUPPORTED_EXTENSIONS, load_document


def test_supported_extensions_contains_expected():
    assert {".pdf", ".docx", ".xlsx", ".xls"} <= set(SUPPORTED_EXTENSIONS)


def test_load_document_rejects_unsupported_extension(tmp_path: Path):
    path = tmp_path / "nota.txt"
    path.write_text("hola")
    with pytest.raises(ValueError, match="no soportada"):
        load_document(path)


def test_load_xlsx_produces_one_document_per_sheet_with_source_metadata(tmp_path: Path):
    path = tmp_path / "productos.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Hoja1"
    sheet.append(["SKU", "Nombre", "Precio"])
    sheet.append(["PRD-001", "Router X100", 199.0])
    workbook.save(path)

    docs = load_document(path)

    assert len(docs) == 1
    assert "PRD-001" in docs[0].page_content
    assert docs[0].metadata["source"] == "productos.xlsx"
    assert docs[0].metadata["source_path"] == str(path)
    assert docs[0].metadata["sheet"] == "Hoja1"


def test_load_xlsx_skips_empty_sheets(tmp_path: Path):
    path = tmp_path / "vacio.xlsx"
    workbook = openpyxl.Workbook()
    workbook.active.title = "Vacia"
    workbook.save(path)

    docs = load_document(path)

    assert docs == []
