"""Instancia el ChatModel de LangChain correspondiente a cada proveedor."""
from __future__ import annotations

from langchain_core.language_models import BaseChatModel

from agents_core.config import AgentConfig


def build_chat_model(config: AgentConfig) -> BaseChatModel:
    if config.provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=config.model, google_api_key=config.api_key)
    if config.provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=config.model, api_key=config.api_key)
    if config.provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=config.model, api_key=config.api_key)
    raise ValueError(f"Proveedor de agente no soportado: '{config.provider}'")
