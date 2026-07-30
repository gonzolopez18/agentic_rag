"""Configuración centralizada, compartida por todos los microservicios.

Cada servicio importa `get_settings()` y lee solo los campos que le interesan;
mantener un único esquema evita que las variables de entorno diverjan entre
servicios y documenta en un solo lugar todo lo que el sistema necesita.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM providers
    google_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    # Usado solo por embedding_service (el único proceso que instancia el
    # modelo). "local" corre en el propio contenedor via sentence-transformers
    # — sin llamadas de red ni límites de cuota; "google"/"openai" quedan
    # disponibles como alternativa.
    embeddings_provider: str = "local"
    embeddings_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    # LangSmith
    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "rag-agentico-empresarial"
    langchain_endpoint: str = "https://api.smith.langchain.com"

    # Seguridad
    jwt_secret: str = "insecure-dev-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    bootstrap_admin_user: str = "admin"
    bootstrap_admin_display_name: str = "Administrador"
    bootstrap_admin_password: str = "admin"

    # Rutas de datos
    public_docs_dir: str = "./data/docs"
    confidential_docs_dir: str = "./data/confidential_docs"
    chroma_public_dir: str = "./data/chroma_public"
    chroma_confidential_dir: str = "./data/chroma_confidential"
    manifest_db_path: str = "./data/manifests/manifest.db"
    auth_db_path: str = "./data/auth/auth.db"
    monitoring_db_path: str = "./data/monitoring/monitoring.db"
    tickets_db_path: str = "./data/tickets/tickets.db"

    # URLs internas
    auth_service_url: str = "http://localhost:8001"
    ingestion_service_url: str = "http://localhost:8002"
    confidential_mcp_url: str = "http://localhost:8004/mcp"
    orchestrator_service_url: str = "http://localhost:8005"
    monitoring_service_url: str = "http://localhost:8006"
    embedding_service_url: str = "http://localhost:8007"

    # Retrieval / RAG
    chunk_size: int = 1000
    chunk_overlap: int = 150
    hybrid_top_k: int = 8
    hybrid_bm25_weight: float = 0.4
    hybrid_vector_weight: float = 0.6
    rerank_top_n: int = 5
    # Multilingüe (el default de sentence-transformers, ms-marco-MiniLM, es
    # solo inglés — no sirve para rerankear texto en español).
    cross_encoder_model: str = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
    groundedness_threshold: float = 0.6
    reindex_interval_minutes: int = 0

    # Logging
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
