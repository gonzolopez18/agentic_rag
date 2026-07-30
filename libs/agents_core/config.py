"""Carga y validación de `agents_config.yaml`."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

Provider = Literal["google", "openai", "anthropic"]

DEFAULT_CONFIG_PATH = Path(__file__).with_name("agents_config.yaml")


class AgentConfig(BaseModel):
    provider: Provider
    model: str
    api_key_env: str
    priority: int = Field(ge=1, le=3)
    enabled: bool = True

    @property
    def api_key(self) -> str:
        return os.environ.get(self.api_key_env, "")


class AgentsConfig(BaseModel):
    agents: list[AgentConfig]

    @model_validator(mode="after")
    def _max_three_agents(self) -> "AgentsConfig":
        if len(self.agents) > 3:
            raise ValueError("Se soportan como máximo 3 agentes configurados")
        return self

    def active_agents(self) -> list[AgentConfig]:
        """Agentes habilitados y con API key presente, ordenados por prioridad."""
        usable = [agent for agent in self.agents if agent.enabled and agent.api_key]
        return sorted(usable, key=lambda agent: agent.priority)


def load_agents_config(path: Path | None = None) -> AgentsConfig:
    config_path = path or DEFAULT_CONFIG_PATH
    with config_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return AgentsConfig(**raw)
