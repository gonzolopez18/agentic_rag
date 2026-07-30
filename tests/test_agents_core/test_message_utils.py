from __future__ import annotations

from langchain_core.messages import AIMessage

from agents_core.message_utils import extract_text


def test_extract_text_from_plain_string_content():
    message = AIMessage(content="respuesta simple")
    assert extract_text(message) == "respuesta simple"


def test_extract_text_from_list_of_text_blocks():
    message = AIMessage(
        content=[
            {"type": "text", "text": "Hola, "},
            {"type": "text", "text": "¿en qué te ayudo?"},
        ]
    )
    assert extract_text(message) == "Hola, ¿en qué te ayudo?"


def test_extract_text_ignores_non_text_blocks():
    """Reproduce el caso real: Gemini devuelve un bloque de texto + un bloque
    de datos (thought signature / metadata) que no es texto legible."""
    message = AIMessage(
        content=[
            {"type": "text", "text": "La respuesta es 42."},
            {"type": "thought_signature", "data": "NXF20Ca6r51EBvm/Og=="},
        ]
    )
    assert extract_text(message) == "La respuesta es 42."


def test_extract_text_handles_plain_string_items_in_list():
    message = AIMessage(content=["parte uno ", "parte dos"])
    assert extract_text(message) == "parte uno parte dos"


def test_extract_text_empty_list_returns_empty_string():
    message = AIMessage(content=[])
    assert extract_text(message) == ""
