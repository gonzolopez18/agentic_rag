"""Acceso a Chroma y al proveedor de embeddings.

El proveedor de embeddings es fijo (no rota con el fallback de agentes de
chat): mezclar espacios de embeddings distintos en una misma colección
rompería la búsqueda semántica, así que se configura una sola vez via
`EMBEDDINGS_PROVIDER`/`EMBEDDINGS_MODEL`.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.embeddings import Embeddings

if TYPE_CHECKING:
    from langchain_chroma import Chroma


def get_embeddings(
    provider: str,
    model: str,
    *,
    google_api_key: str = "",
    openai_api_key: str = "",
) -> Embeddings:
    provider = provider.lower()
    if provider == "google":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(model=model, google_api_key=google_api_key)
    if provider == "openai":
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(model=model, api_key=openai_api_key)
    if provider == "local":
        # Corre en el propio contenedor (CPU) vía sentence-transformers: sin
        # límites de cuota ni llamadas de red, a costa de una imagen más
        # pesada (trae torch) y de gastar CPU/RAM del host en cada embed.
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=model)
    raise ValueError(f"Proveedor de embeddings no soportado: '{provider}'")


def get_vector_store(*, persist_dir: str, collection_name: str, embeddings: Embeddings) -> "Chroma":
    """Abre (o crea, si no existe) la colección persistente de Chroma.

    Import perezoso: servicios que solo necesitan `get_embeddings()` (como
    `embedding_service`) no deberían tener que instalar `langchain-chroma`.
    """
    from langchain_chroma import Chroma

    return Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=persist_dir,
    )
