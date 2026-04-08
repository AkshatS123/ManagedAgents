from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Callable, Optional

import anthropic

from claude_parallel.core.retry import SessionError
from claude_parallel.models.task import TaskResult, TaskSpec, TaskStatus


def _build_user_message(prompt: str) -> dict:
    return {
        "type": "user.message",
        "content": [{"type": "text", "text": prompt}],
    }


def _get_or_create_ephemeral_agent(
    client: anthropic.Anthropic,
    agent_id: str,
    system_override: str,
) -> str:
    base = client.beta.agents.retrieve(agent_id)
    ephemeral = client.beta.agents.create(
        name=f"{base.name}-override",
        model=base.model if hasattr(base, "model") else "claude-sonnet-4-6",
        system=system_override,
        tools=base.tools if hasattr(base, "tools") else [{"type": "agent_toolset_20260401"}],
    )
    return ephemeral.id


def _blocking_stream(
    client: anthropic.Anthropic,
    session_id: str,
    task: TaskSpec,
    status_callback: Optional[Callable[[str, TaskStatus, str], None]],
) -> str:
    chunks: list[str] = []

    with client.beta.sessions.events.stream(session_id) as stream:
        client.beta.sessions.events.send(
            session_id,
            events=[_build_user_message(task.prompt)],
        )

        if status_callback:
            status_callback(task.id, TaskStatus.RUNNING, "streaming...")

        for event in stream:
            event_type = getattr(event, "type", None)

            if event_type == "agent.message":
                content = getattr(event, "content", [])
                for block in content:
                    block_type = getattr(block, "type", None)
                    if block_type == "text":
                        chunks.append(block.text)

            elif event_type == "session.status_idle":
                break

            elif event_type == "session.error":
                error_detail = getattr(event, "error", str(event))
                raise SessionError(str(error_detail))

    return "".join(chunks)


async def run_task(
    client: anthropic.Anthropic,
    task: TaskSpec,
    agent_id: str,
    env_id: str,
    status_callback: Optional[Callable[[str, TaskStatus, str], None]] = None,
    attempt: int = 1,
) -> TaskResult:
    started_at = datetime.now(timezone.utc)
    session_id: Optional[str] = None

    try:
        # Resolve effective agent (ephemeral if system_override)
        effective_agent_id = agent_id
        if task.system_override:
            effective_agent_id = await asyncio.get_running_loop().run_in_executor(
                None,
                _get_or_create_ephemeral_agent,
                client,
                agent_id,
                task.system_override,
            )

        # Create session
        session = await asyncio.get_running_loop().run_in_executor(
            None,
            lambda: client.beta.sessions.create(
                agent=effective_agent_id,
                environment_id=env_id,
            ),
        )
        session_id = session.id

        # Stream (blocking I/O wrapped in executor)
        output = await asyncio.wait_for(
            asyncio.get_running_loop().run_in_executor(
                None,
                _blocking_stream,
                client,
                session_id,
                task,
                status_callback,
            ),
            timeout=task.timeout_seconds,
        )

        finished_at = datetime.now(timezone.utc)
        return TaskResult(
            task_id=task.id,
            status=TaskStatus.SUCCESS,
            output=output,
            session_id=session_id,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            attempt=attempt,
            metadata=task.metadata,
        )

    except asyncio.TimeoutError:
        finished_at = datetime.now(timezone.utc)
        return TaskResult(
            task_id=task.id,
            status=TaskStatus.FAILED,
            output="",
            session_id=session_id,
            started_at=started_at,
            finished_at=finished_at,
            duration_seconds=(finished_at - started_at).total_seconds(),
            attempt=attempt,
            error=f"Timed out after {task.timeout_seconds}s",
            metadata=task.metadata,
        )
