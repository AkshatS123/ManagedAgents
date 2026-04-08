from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class TaskSpec:
    id: str
    prompt: str
    system_override: Optional[str] = None
    max_retries: int = 2
    timeout_seconds: int = 300
    metadata: dict = field(default_factory=dict)


@dataclass
class TaskResult:
    task_id: str
    status: TaskStatus
    output: str
    session_id: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    attempt: int = 1
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)
