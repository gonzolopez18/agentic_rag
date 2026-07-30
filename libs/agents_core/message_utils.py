"""Normaliza el `content` de un `AIMessage` a texto plano.

Algunos modelos (ej. Gemini con bloques de "thinking"/metadata) devuelven
`message.content` como una lista de bloques en vez de un string — LangChain
tipa esto como `str | list[str | dict]` en `BaseMessage.content`. El resto
del código (armar la respuesta al usuario, parsear el JSON del juez de
groundedness) espera un string plano, así que se normaliza acá una sola vez.
"""
from __future__ import annotations

from langchain_core.messages import BaseMessage


def extract_text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "".join(parts)
    return str(content)
