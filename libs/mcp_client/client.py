"""Cliente MCP usado por el orquestador para consultar la base confidencial.

Esta es la ÚNICA vía por la que el orquestador toca datos confidenciales:
nunca tiene acceso directo (ni de filesystem, ni de red distinta a esta) al
Chroma confidencial. El JWT del usuario se reenvía tal cual al servidor MCP,
que lo vuelve a verificar por su cuenta — el orquestador no decide el rol,
solo lo propone y el MCP lo confirma.
"""
from __future__ import annotations

import json
import logging

from langchain_core.documents import Document
from mcp import ClientSession

# mcp SDK v2: la función se renombró (`streamablehttp_client` ->
# `streamable_http_client`) y ahora el context manager yieldea una tupla de
# 2 (read/write stream), no de 3.
from mcp.client.streamable_http import streamable_http_client

logger = logging.getLogger("mcp_client.client")

TOOL_NAME = "search_confidential"


async def search_confidential(
    *,
    server_url: str,
    query: str,
    auth_token: str | None,
    top_k: int = 5,
) -> list[Document]:
    if not auth_token:
        # Sin token el servidor lo va a rechazar igual; se evita la llamada de red.
        return []

    try:
        async with streamable_http_client(server_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await session.call_tool(
                    TOOL_NAME,
                    {"query": query, "auth_token": auth_token, "top_k": top_k},
                )
    except Exception as exc:  # noqa: BLE001 - una falla del MCP no debe tumbar el chat
        logger.warning("Fallo consultando el MCP confidencial: %s", exc)
        return []

    if result.isError:
        logger.warning("El MCP confidencial devolvió error: %s", result.content)
        return []

    if not result.content:
        return []

    raw_text = getattr(result.content[0], "text", "[]")
    try:
        items = json.loads(raw_text)
    except json.JSONDecodeError:
        logger.warning("Respuesta del MCP confidencial no es JSON válido")
        return []

    return [Document(page_content=item["page_content"], metadata=item["metadata"]) for item in items]
