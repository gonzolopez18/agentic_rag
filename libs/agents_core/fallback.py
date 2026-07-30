"""Wrapper de fallback multi-proveedor: prueba los agentes configurados en
orden de prioridad y pasa al siguiente cuando el actual agota cuota / da
rate-limit, registrando cuál terminó respondiendo (lo consume el nodo de
monitoreo del orquestador).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool

from agents_core.config import AgentConfig, load_agents_config
from agents_core.factory import build_chat_model

logger = logging.getLogger("agents_core.fallback")

# Fragmentos típicos de mensajes de error de cuota/rate-limit entre proveedores
# (OpenAI, Google, Anthropic no comparten tipo de excepción, así que se
# inspecciona el texto del error en vez de acoplarse a cada SDK).
_RETRYABLE_ERROR_MARKERS = (
    "429",
    "rate limit",
    "rate_limit",
    "quota",
    "resource_exhausted",
    "insufficient_quota",
    "overloaded",
    "503",
)


class NoAgentsAvailableError(RuntimeError):
    """No hay agentes configurados/disponibles, o se agotaron todos."""


def _is_retryable(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(marker in text for marker in _RETRYABLE_ERROR_MARKERS)


@dataclass
class AgentInvocationResult:
    message: BaseMessage
    agent_used: str
    attempts: list[str] = field(default_factory=list)
    total_tokens: int = 0

    @staticmethod
    def _extract_total_tokens(message: BaseMessage) -> int:
        # `usage_metadata` es un campo estándar de LangChain (no todos los
        # proveedores/modelos lo completan; si falta, se cuenta como 0 en vez
        # de romper la corrida por una métrica que es best-effort).
        usage = getattr(message, "usage_metadata", None)
        if not usage:
            return 0
        return int(usage.get("total_tokens", 0) or 0)


class FallbackChatAgent:
    def __init__(self, configs: list[AgentConfig]):
        if not configs:
            raise NoAgentsAvailableError(
                "No hay agentes habilitados con API key configurada. "
                "Revisar libs/agents_core/agents_config.yaml y las variables *_API_KEY del .env."
            )
        self._configs = sorted(configs, key=lambda cfg: cfg.priority)
        self._models: dict[str, BaseChatModel] = {}

    @staticmethod
    def _label(config: AgentConfig) -> str:
        return f"{config.provider}:{config.model}"

    def _get_model(self, config: AgentConfig) -> BaseChatModel:
        label = self._label(config)
        if label not in self._models:
            self._models[label] = build_chat_model(config)
        return self._models[label]

    def invoke(
        self,
        messages,
        *,
        tools: list[BaseTool] | None = None,
        config: RunnableConfig | None = None,
    ) -> AgentInvocationResult:
        attempts: list[str] = []
        last_exc: Exception | None = None

        for agent_config in self._configs:
            label = self._label(agent_config)
            attempts.append(label)
            try:
                model = self._get_model(agent_config)
                bound = model.bind_tools(tools) if tools else model
                result = bound.invoke(messages, config=config)
                return AgentInvocationResult(
                    message=result,
                    agent_used=label,
                    attempts=attempts,
                    total_tokens=AgentInvocationResult._extract_total_tokens(result),
                )
            except Exception as exc:  # noqa: BLE001 - se evalúa y se decide reintentar o propagar
                last_exc = exc
                if _is_retryable(exc):
                    logger.warning(
                        "Agente '%s' agotado/no disponible (%s); probando el siguiente", label, exc
                    )
                    continue
                logger.error("Agente '%s' falló con un error no reintentable: %s", label, exc)
                raise

        raise NoAgentsAvailableError(
            f"Se agotaron todos los agentes configurados ({', '.join(attempts)}). Último error: {last_exc}"
        ) from last_exc


def build_fallback_agent(config_path=None) -> FallbackChatAgent:
    agents_config = load_agents_config(config_path)
    return FallbackChatAgent(agents_config.active_agents())
