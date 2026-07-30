from __future__ import annotations

import pytest

from agents_core.config import AgentsConfig, load_agents_config


def test_default_config_loads_and_has_google_enabled(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "fake-key")
    config = load_agents_config()
    assert len(config.agents) == 3

    google = next(a for a in config.agents if a.provider == "google")
    assert google.enabled is True
    assert google.priority == 1

    active = config.active_agents()
    assert [a.provider for a in active] == ["google"]


def test_active_agents_excludes_enabled_agent_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    raw = {
        "agents": [
            {"provider": "openai", "model": "m", "api_key_env": "OPENAI_API_KEY", "priority": 1, "enabled": True},
        ]
    }
    config = AgentsConfig(**raw)
    assert config.active_agents() == []


def test_active_agents_respects_priority_order(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "g")
    monkeypatch.setenv("OPENAI_API_KEY", "o")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a")

    raw = {
        "agents": [
            {"provider": "anthropic", "model": "m", "api_key_env": "ANTHROPIC_API_KEY", "priority": 3, "enabled": True},
            {"provider": "google", "model": "m", "api_key_env": "GOOGLE_API_KEY", "priority": 1, "enabled": True},
            {"provider": "openai", "model": "m", "api_key_env": "OPENAI_API_KEY", "priority": 2, "enabled": True},
        ]
    }
    config = AgentsConfig(**raw)
    active = config.active_agents()
    assert [a.provider for a in active] == ["google", "openai", "anthropic"]


def test_rejects_more_than_three_agents():
    raw = {
        "agents": [
            {"provider": "google", "model": "m", "api_key_env": "GOOGLE_API_KEY", "priority": 1},
            {"provider": "openai", "model": "m", "api_key_env": "OPENAI_API_KEY", "priority": 2},
            {"provider": "anthropic", "model": "m", "api_key_env": "ANTHROPIC_API_KEY", "priority": 3},
            {"provider": "google", "model": "m2", "api_key_env": "GOOGLE_API_KEY", "priority": 3},
        ]
    }
    with pytest.raises(ValueError, match="máximo 3"):
        AgentsConfig(**raw)
