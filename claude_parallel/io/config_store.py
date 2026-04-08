from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Optional

import anthropic

from claude_parallel.models.config import AgentRef, AppConfig, EnvRef

CONFIG_DIR = Path.home() / ".claude-parallel"
CONFIG_FILE = CONFIG_DIR / "config.json"


class ConfigStore:
    def load(self) -> AppConfig:
        if not CONFIG_FILE.exists():
            return AppConfig()
        raw = json.loads(CONFIG_FILE.read_text())
        agents = {
            name: AgentRef(**data)
            for name, data in raw.get("agents", {}).items()
        }
        envs = {
            name: EnvRef(**data)
            for name, data in raw.get("envs", {}).items()
        }
        return AppConfig(
            api_key=raw.get("api_key"),
            default_agent_id=raw.get("default_agent_id"),
            default_env_id=raw.get("default_env_id"),
            default_concurrency=raw.get("default_concurrency", 5),
            default_output_dir=raw.get("default_output_dir", "./results"),
            agents=agents,
            envs=envs,
        )

    def save(self, config: AppConfig) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data: dict = {
            "default_agent_id": config.default_agent_id,
            "default_env_id": config.default_env_id,
            "default_concurrency": config.default_concurrency,
            "default_output_dir": config.default_output_dir,
            "agents": {
                name: {"id": a.id, "name": a.name, "model": a.model, "description": a.description}
                for name, a in config.agents.items()
            },
            "envs": {
                name: {"id": e.id, "name": e.name, "networking": e.networking, "description": e.description}
                for name, e in config.envs.items()
            },
        }
        if config.api_key:
            data["api_key"] = config.api_key
        CONFIG_FILE.write_text(json.dumps(data, indent=2))
        CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 600

    def get_client(self, api_key_override: Optional[str] = None) -> anthropic.Anthropic:
        config = self.load()
        key = api_key_override or config.api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ValueError(
                "No API key found. Set ANTHROPIC_API_KEY env var or run: claude-parallel config set api_key YOUR_KEY"
            )
        return anthropic.Anthropic(api_key=key)

    def resolve_agent_id(self, name_or_id: str, config: Optional[AppConfig] = None) -> str:
        cfg = config or self.load()
        if name_or_id in cfg.agents:
            return cfg.agents[name_or_id].id
        return name_or_id

    def resolve_env_id(self, name_or_id: str, config: Optional[AppConfig] = None) -> str:
        cfg = config or self.load()
        if name_or_id in cfg.envs:
            return cfg.envs[name_or_id].id
        return name_or_id
