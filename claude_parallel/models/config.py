from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class AgentRef:
    id: str
    name: str
    model: str
    description: str = ""


@dataclass
class EnvRef:
    id: str
    name: str
    networking: str = "unrestricted"
    description: str = ""


@dataclass
class AppConfig:
    api_key: Optional[str] = None
    default_agent_id: Optional[str] = None
    default_env_id: Optional[str] = None
    default_concurrency: int = 5
    default_output_dir: str = "./results"
    agents: dict[str, AgentRef] = field(default_factory=dict)
    envs: dict[str, EnvRef] = field(default_factory=dict)
