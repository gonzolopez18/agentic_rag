from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage

from agents_core import fallback as fallback_module
from agents_core.config import AgentConfig
from agents_core.fallback import FallbackChatAgent, NoAgentsAvailableError


class _FakeModel:
    """Reemplaza al ChatModel real — evita llamar a una API de verdad."""

    def __init__(self, label: str, *, error: Exception | None = None, usage_metadata: dict | None = None):
        self.label = label
        self.error = error
        self.usage_metadata = usage_metadata

    def bind_tools(self, tools):
        return self

    def invoke(self, messages, config=None):
        if self.error is not None:
            raise self.error
        return AIMessage(content=f"respuesta de {self.label}", usage_metadata=self.usage_metadata)


def _configs() -> list[AgentConfig]:
    return [
        AgentConfig(provider="google", model="m1", api_key_env="GOOGLE_API_KEY", priority=1, enabled=True),
        AgentConfig(provider="openai", model="m2", api_key_env="OPENAI_API_KEY", priority=2, enabled=True),
    ]


def test_no_configs_raises_immediately():
    with pytest.raises(NoAgentsAvailableError):
        FallbackChatAgent([])


def test_first_agent_success_does_not_touch_second(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel("google")
    fake_secondary = _FakeModel("openai")
    calls: list[str] = []

    def fake_build(config: AgentConfig):
        calls.append(config.provider)
        return fake_primary if config.provider == "google" else fake_secondary

    monkeypatch.setattr(fallback_module, "build_chat_model", fake_build)

    result = agent.invoke([])
    assert result.agent_used == "google:m1"
    assert calls == ["google"]


def test_quota_error_falls_back_to_next_agent(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel("google", error=Exception("429 Resource exhausted: quota"))
    fake_secondary = _FakeModel("openai")

    monkeypatch.setattr(
        fallback_module,
        "build_chat_model",
        lambda config: fake_primary if config.provider == "google" else fake_secondary,
    )

    result = agent.invoke([])
    assert result.agent_used == "openai:m2"
    assert result.attempts == ["google:m1", "openai:m2"]


def test_non_retryable_error_propagates_without_trying_next_agent(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel("google", error=ValueError("prompt inválido"))
    fake_secondary = _FakeModel("openai")

    monkeypatch.setattr(
        fallback_module,
        "build_chat_model",
        lambda config: fake_primary if config.provider == "google" else fake_secondary,
    )

    with pytest.raises(ValueError, match="prompt inválido"):
        agent.invoke([])


def test_extracts_total_tokens_from_usage_metadata(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel(
        "google", usage_metadata={"input_tokens": 100, "output_tokens": 50, "total_tokens": 150}
    )
    monkeypatch.setattr(fallback_module, "build_chat_model", lambda config: fake_primary)

    result = agent.invoke([])
    assert result.total_tokens == 150


def test_total_tokens_defaults_to_zero_when_usage_metadata_missing(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel("google")  # sin usage_metadata
    monkeypatch.setattr(fallback_module, "build_chat_model", lambda config: fake_primary)

    result = agent.invoke([])
    assert result.total_tokens == 0


def test_all_agents_exhausted_raises_no_agents_available(monkeypatch):
    agent = FallbackChatAgent(_configs())
    fake_primary = _FakeModel("google", error=Exception("429 quota"))
    fake_secondary = _FakeModel("openai", error=Exception("503 overloaded"))

    monkeypatch.setattr(
        fallback_module,
        "build_chat_model",
        lambda config: fake_primary if config.provider == "google" else fake_secondary,
    )

    with pytest.raises(NoAgentsAvailableError):
        agent.invoke([])
