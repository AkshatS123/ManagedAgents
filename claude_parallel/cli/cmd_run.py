from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import anyio
import click
from rich.console import Console
from rich.table import Table

from claude_parallel.core.retry import RetryPolicy
from claude_parallel.core.runner import RunConfig, run_tasks
from claude_parallel.display.progress import ParallelProgress
from claude_parallel.io.config_store import ConfigStore
from claude_parallel.io.output_writer import OutputWriter
from claude_parallel.io.task_loader import load_tasks
from claude_parallel.models.task import TaskStatus

console = Console()
store = ConfigStore()


@click.command("run")
@click.argument("tasks_file", type=click.Path(exists=True, path_type=Path))
@click.option("--agent", "-a", "agent_ref", default=None,
              help="Agent name or ID (overrides config default)")
@click.option("--env", "-e", "env_ref", default=None,
              help="Environment name or ID (overrides config default)")
@click.option("--concurrency", "-n", default=None, type=int,
              help="Max parallel sessions (default from config, fallback 5)")
@click.option("--output-dir", "-o", default=None, type=click.Path(path_type=Path),
              help="Output directory (default: ./results)")
@click.option("--dry-run", is_flag=True,
              help="Validate tasks and print plan without executing")
@click.option("--retry", default=None, type=int, help="Override max retries per task")
@click.option("--timeout", default=None, type=int, help="Per-task timeout in seconds")
@click.option("--fail-fast", is_flag=True, help="Stop all tasks on first failure")
@click.option("--no-progress", is_flag=True, help="Disable rich progress display (CI mode)")
@click.pass_context
def cmd_run(
    ctx: click.Context,
    tasks_file: Path,
    agent_ref: str | None,
    env_ref: str | None,
    concurrency: int | None,
    output_dir: Path | None,
    dry_run: bool,
    retry: int | None,
    timeout: int | None,
    fail_fast: bool,
    no_progress: bool,
) -> None:
    """Run tasks in parallel across Claude Managed Agent sessions."""
    api_key = ctx.obj.get("api_key") if ctx.obj else None
    config = store.load()

    # Resolve agent
    raw_agent = agent_ref or config.default_agent_id
    if not raw_agent:
        raise click.UsageError(
            "No agent specified. Use --agent or run: claude-parallel agents set-default AGENT_ID"
        )
    agent_id = store.resolve_agent_id(raw_agent, config)

    # Resolve env
    raw_env = env_ref or config.default_env_id
    if not raw_env:
        raise click.UsageError(
            "No environment specified. Use --env or run: claude-parallel envs set-default ENV_ID"
        )
    env_id = store.resolve_env_id(raw_env, config)

    # Resolve concurrency and output dir
    n = concurrency or config.default_concurrency
    out_dir = output_dir or Path(config.default_output_dir)

    # Load tasks
    try:
        tasks = load_tasks(tasks_file)
    except (ValueError, KeyError) as exc:
        raise click.UsageError(f"Invalid tasks file: {exc}")

    if not tasks:
        console.print("[yellow]No tasks found in file.[/yellow]")
        return

    # Apply CLI overrides to each task
    if retry is not None or timeout is not None:
        for t in tasks:
            if retry is not None:
                t.max_retries = retry
            if timeout is not None:
                t.timeout_seconds = timeout

    # Print plan
    plan_table = Table(title="Run plan", show_header=True)
    plan_table.add_column("Setting")
    plan_table.add_column("Value")
    plan_table.add_row("Tasks file", str(tasks_file))
    plan_table.add_row("Task count", str(len(tasks)))
    plan_table.add_row("Agent ID", agent_id)
    plan_table.add_row("Env ID", env_id)
    plan_table.add_row("Concurrency", str(n))
    plan_table.add_row("Output dir", str(out_dir))
    plan_table.add_row("Fail-fast", str(fail_fast))
    console.print(plan_table)

    if dry_run:
        console.print()
        console.print("[bold]Tasks:[/bold]")
        for t in tasks:
            console.print(f"  [cyan]{t.id}[/cyan]  {t.prompt[:80]}{'...' if len(t.prompt) > 80 else ''}")
        console.print()
        console.print("[dim]Dry run — no sessions created.[/dim]")
        return

    # Execute
    client = store.get_client(api_key)
    writer = OutputWriter(out_dir)
    started_at = datetime.now(timezone.utc)

    run_config = RunConfig(
        agent_id=agent_id,
        env_id=env_id,
        concurrency=n,
        retry_policy=RetryPolicy(),
        output_dir=out_dir,
        fail_fast=fail_fast,
    )

    force_plain = no_progress or not sys.stdout.isatty()
    progress = ParallelProgress(tasks, concurrency=n)

    def on_result(result) -> None:
        writer.write_task_result(result, next(t for t in tasks if t.id == result.task_id))
        progress.update(result.task_id, result.status, result.error or "")

    with progress:
        results = anyio.run(
            run_tasks,
            client,
            tasks,
            run_config,
            progress.update,
            on_result,
        )

    finished_at = datetime.now(timezone.utc)
    run_meta = writer.build_run_meta(agent_id, env_id, n, started_at, finished_at)
    summary_path = writer.write_summary(results, tasks, run_meta)

    progress.print_final_summary(results)
    console.print(f"\nSummary: {summary_path}")
    console.print(f"Results: {out_dir}/")

    failed = sum(1 for r in results if r and r.status == TaskStatus.FAILED)
    sys.exit(1 if failed else 0)
