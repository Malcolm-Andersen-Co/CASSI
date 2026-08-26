"""Loads config.yaml into typed objects.

Relative paths in the config resolve against the repo root, not the current
working directory, so the backend behaves the same however it's launched.
Environment variables (see .env.example) override the file for the handful of
settings that legitimately differ per machine.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


class ConfigError(Exception):
    """Raised when the config file is missing, malformed, or incomplete."""


@dataclass(frozen=True)
class ServerConfig:
    host: str
    port: int


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str
    request_timeout_seconds: float


@dataclass(frozen=True)
class SearxngConfig:
    base_url: str


@dataclass(frozen=True)
class CompactionConfig:
    trigger_ratio: float
    keep_recent_turns: int


@dataclass(frozen=True)
class LoggingConfig:
    level: str
    file: Path


@dataclass(frozen=True)
class AgentConfig:
    """One agent's identity and permissions.

    `tools` is the enforced allowlist. A tool absent from this tuple cannot be
    executed by this agent, whatever the model asks for — the check lives in the
    tool registry, not in the prompt.
    """

    id: str
    name: str
    model: str
    personality: str
    voice_model: str | None
    tools: tuple[str, ...]


@dataclass(frozen=True)
class Config:
    server: ServerConfig
    ollama: OllamaConfig
    searxng: SearxngConfig
    workspace_root: Path
    compaction: CompactionConfig
    db_path: Path
    logging: LoggingConfig
    agents: dict[str, AgentConfig]

    def agent(self, agent_id: str) -> AgentConfig:
        try:
            return self.agents[agent_id]
        except KeyError:
            known = ", ".join(sorted(self.agents))
            raise ConfigError(f"No agent {agent_id!r} in config. Known agents: {known}") from None


def _resolve(path_value: str) -> Path:
    """Resolve a config path against the repo root unless it's already absolute."""
    path = Path(path_value).expanduser()
    return path.resolve() if path.is_absolute() else (REPO_ROOT / path).resolve()


def _require(section: dict[str, Any], key: str, where: str) -> Any:
    if key not in section:
        raise ConfigError(f"Missing required key {key!r} in {where}")
    return section[key]


def _agent_from_yaml(agent_id: str, raw: dict[str, Any]) -> AgentConfig:
    where = f"agents.{agent_id}"
    tools = raw.get("tools") or []
    if not isinstance(tools, list):
        raise ConfigError(f"{where}.tools must be a list")
    return AgentConfig(
        id=agent_id,
        name=_require(raw, "name", where),
        model=_require(raw, "model", where),
        personality=raw.get("personality", ""),
        voice_model=raw.get("voice_model"),
        tools=tuple(tools),
    )


def load_config(path: Path | str = DEFAULT_CONFIG_PATH) -> Config:
    """Read config.yaml, apply environment overrides, and return typed config."""
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")

    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}

    server_raw = raw.get("server", {})
    ollama_raw = raw.get("ollama", {})
    searxng_raw = raw.get("searxng", {})
    workspace_raw = raw.get("workspace", {})
    compaction_raw = raw.get("compaction", {})
    memory_raw = raw.get("memory", {})
    logging_raw = raw.get("logging", {})

    agents_raw = raw.get("agents") or {}
    if not agents_raw:
        raise ConfigError("Config defines no agents")

    return Config(
        server=ServerConfig(
            host=os.getenv("CASSI_HOST", server_raw.get("host", "0.0.0.0")),
            port=int(os.getenv("CASSI_PORT", server_raw.get("port", 8000))),
        ),
        ollama=OllamaConfig(
            base_url=os.getenv(
                "OLLAMA_BASE_URL", ollama_raw.get("base_url", "http://localhost:11434")
            ).rstrip("/"),
            request_timeout_seconds=float(ollama_raw.get("request_timeout_seconds", 120)),
        ),
        searxng=SearxngConfig(
            base_url=os.getenv(
                "SEARXNG_BASE_URL", searxng_raw.get("base_url", "http://localhost:8080")
            ).rstrip("/"),
        ),
        workspace_root=_resolve(
            os.getenv("CASSI_WORKSPACE_ROOT", workspace_raw.get("root", "./workspace"))
        ),
        compaction=CompactionConfig(
            trigger_ratio=float(compaction_raw.get("trigger_ratio", 0.75)),
            keep_recent_turns=int(compaction_raw.get("keep_recent_turns", 6)),
        ),
        db_path=_resolve(memory_raw.get("db_path", "./cassi.db")),
        logging=LoggingConfig(
            level=str(logging_raw.get("level", "INFO")).upper(),
            file=_resolve(logging_raw.get("file", "./logs/cassi.log")),
        ),
        agents={
            agent_id: _agent_from_yaml(agent_id, agent_raw or {})
            for agent_id, agent_raw in agents_raw.items()
        },
    )
