from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from claude_parallel.models.task import TaskSpec


def load_tasks(path: Path) -> list[TaskSpec]:
    raw = json.loads(path.read_text())

    # Shorthand: bare list of strings
    if isinstance(raw, list):
        return _parse_task_list(raw, defaults={})

    # Envelope form: {"defaults": {...}, "tasks": [...]}
    if isinstance(raw, dict):
        defaults = raw.get("defaults", {})
        task_list = raw.get("tasks", [])
        if not isinstance(task_list, list):
            raise ValueError("tasks.json envelope must have a 'tasks' array")
        return _parse_task_list(task_list, defaults=defaults)

    raise ValueError(f"Unrecognised tasks.json format in {path}")


def _parse_task_list(items: list[Any], defaults: dict) -> list[TaskSpec]:
    tasks: list[TaskSpec] = []
    seen_ids: set[str] = set()

    for i, item in enumerate(items):
        if isinstance(item, str):
            spec = _make_spec(
                raw={"prompt": item},
                index=i,
                defaults=defaults,
            )
        elif isinstance(item, dict):
            spec = _make_spec(raw=item, index=i, defaults=defaults)
        else:
            raise ValueError(f"Task at index {i} must be a string or object, got {type(item)}")

        if spec.id in seen_ids:
            raise ValueError(f"Duplicate task id: '{spec.id}'")
        seen_ids.add(spec.id)

        if not spec.prompt.strip():
            raise ValueError(f"Task '{spec.id}' has an empty prompt")

        tasks.append(spec)

    return tasks


def _make_spec(raw: dict, index: int, defaults: dict) -> TaskSpec:
    merged = {**defaults, **raw}
    task_id = merged.get("id") or f"task-{index:04d}"
    return TaskSpec(
        id=str(task_id),
        prompt=merged["prompt"],
        system_override=merged.get("system_override"),
        max_retries=int(merged.get("max_retries", 2)),
        timeout_seconds=int(merged.get("timeout_seconds", 300)),
        metadata=merged.get("metadata", {}),
    )
