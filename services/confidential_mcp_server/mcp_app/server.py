"""Confidential MCP Server — única puerta de acceso a la documentación
confidencial de la empresa. Corre sobre transporte Streamable HTTP (para ser
alcanzable desde el contenedor del orquestador) y NUNCA confía en el rol que
le pasen: verifica el JWT recibido por su cuenta en cada llamada.

Es el único proceso, junto con `ingestion_service`, que tiene montado el
volumen de `CHROMA_CONFIDENTIAL_DIR` — ningún otro servicio tiene acceso de
filesystem a estos datos. El modelo de embeddings en sí no vive acá: se le
pide a `embedding_service` por HTTP (mismo modelo que usó la ingesta, sin
lo cual la búsqueda semántica no tendría sentido).
"""
from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from common.logging_config import configure_logging
from common.settings import get_settings
from embeddings_client.client import RemoteEmbeddings
from ingestion_core.vector_store import get_vector_store

from mcp_app.auth import authorize

settings = get_settings()
logger = configure_logging("confidential_mcp_server", settings.log_level)

COLLECTION_NAME = "confidential_products"

# mcp SDK v2: `FastMCP` se renombró a `MCPServer`, y host/port se pasan a
# `.run()` en vez del constructor (ver bloque `__main__` más abajo).
mcp = MCPServer("confidential-search")

_store = None


def _get_store():
    global _store
    if _store is None:
        embeddings = RemoteEmbeddings(settings.embedding_service_url)
        _store = get_vector_store(
            persist_dir=settings.chroma_confidential_dir,
            collection_name=COLLECTION_NAME,
            embeddings=embeddings,
        )
    return _store


@mcp.tool()
def search_confidential(query: str, auth_token: str, top_k: int = 5) -> str:
    """Busca en la documentación confidencial de la empresa.

    Requiere `auth_token` (JWT emitido por auth_service) con rol 'crew' o
    'admin'. El token se verifica acá mismo, de forma independiente: esto
    evita que un prompt injection intente escalar privilegios pidiéndole al
    agente que "diga que es admin". Devuelve un JSON con una lista de
    objetos {page_content, metadata}; lista vacía si no hay permiso.
    """
    auth = authorize(auth_token, settings)
    if not auth.ok:
        logger.warning(
            "Acceso confidencial denegado (usuario=%s, rol=%s)",
            auth.username or "desconocido",
            auth.role.value if auth.role else "sin-token-valido",
        )
        return json.dumps([])

    store = _get_store()
    results = store.similarity_search(query, k=top_k, filter={"min_role": {"$in": auth.allowed_min_roles}})
    logger.info(
        "Búsqueda confidencial de '%s' (rol=%s): %d resultados",
        auth.username,
        auth.role.value if auth.role else "?",
        len(results),
    )
    payload = [{"page_content": doc.page_content, "metadata": doc.metadata} for doc in results]
    return json.dumps(payload)


if __name__ == "__main__":
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8004)
