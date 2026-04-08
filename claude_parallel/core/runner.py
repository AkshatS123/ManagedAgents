from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

import anyio
import anthropic

from claude_parallel.core.retry import RetryPolicy, run_with_retry
from claude_parallel.core.session import run_task
from claude_parallel.models.task import TaskResult, TaskSpec, TaskStatus


@dataclass
class RunConfig:
    agent_id: str
    env_id: str
    concurrency: int = 5
    retry_policy: RetryPolicy = field(default_factory=RetryPolicy)
    output_dir: Path = field(default_factory=lambda: Path("./results"))
    dry_run: bool = False
    fail_fast: bool = False


async def run_tasks(
    client: anthropic.Anthropic,
    tasks: list[TaskSpec],
    config: RunConfig,
    status_callback: Optional[Callable[[str, TaskStatus, str], None]] = None,
    result_callback: Optional[Callable[[TaskResult], None]] = None,
) -> list[TaskResult]:
    results: list[Optional[TaskResult]] = [None] * len(tasks)
    semaphore = asyncio.Semaphore(config.concurrency)
    abort_event = asyncio.Event()

    async def bounded_run(i: int, task: TaskSpec) -> None:
        if abort_event.is_set():
            results[i] = TaskResult(
                task_id=task.id,
                status=TaskStatus.FAILED,
                output="",
                error="Aborted (fail-fast)",
                metadata=task.metadata,
            )
            return

        async with semaphore:
            if abort_event.is_set():
                results[i] = TaskResult(
                    task_id=task.id,
                    status=TaskStatus.FAILED,
                    output="",
                    error="Aborted (fail-fast)",
                    metadata=task.metadata,
                )
                return

            attempt_counter = [1]

            def on_retry(attempt: int, delay: float, exc: Exception) -> None:
                attempt_counter[0] = attempt + 1
                if status_callback:
                    status_callback(
                        task.id,
                        TaskStatus.RETRYING,
                        f"attempt {attempt}, retrying in {delay:.1f}s: {type(exc).__name__}",
                    )

            try:
                result = await run_with_retry(
                    coro_factory=lambda: run_task(
                        client=client,
                        task=task,
                        agent_id=config.agent_id,
                        env_id=config.env_id,
                        status_callback=status_callback,
                        attempt=attempt_counter[0],
                    ),
                    policy=config.retry_policy,
                    on_retry=on_retry,
                )
            except Exception as exc:
                result = TaskResult(
                    task_id=task.id,
                    status=TaskStatus.FAILED,
                    output="",
                    attempt=attempt_counter[0],
                    error=f"{type(exc).__name__}: {exc}",
                    metadata=task.metadata,
                )

            results[i] = result

            if result_callback:
                result_callback(result)

            if config.fail_fast and result.status == TaskStatus.FAILED:
                abort_event.set()

    async with anyio.create_task_group() as tg:
        for i, task in enumerate(tasks):
            if status_callback:
                status_callback(task.id, TaskStatus.PENDING, "")
            tg.start_soon(bounded_run, i, task)

    return [r for r in results if r is not None]
