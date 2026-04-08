from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

from rich.console import Console
from rich.live import Live
from rich.progress import BarColumn, Progress, TaskID, TextColumn
from rich.table import Table
from rich.text import Text

from claude_parallel.models.task import TaskSpec, TaskStatus

_STATUS_STYLE = {
    TaskStatus.PENDING:  ("◐", "dim white"),
    TaskStatus.RUNNING:  ("⟳", "cyan"),
    TaskStatus.RETRYING: ("↻", "yellow"),
    TaskStatus.SUCCESS:  ("✓", "green"),
    TaskStatus.FAILED:   ("✗", "red"),
}


@dataclass
class _TaskState:
    task_id: str
    status: TaskStatus = TaskStatus.PENDING
    detail: str = ""
    elapsed: float = 0.0
    started_at: Optional[float] = None


class ParallelProgress:
    def __init__(self, tasks: list[TaskSpec], concurrency: int, title: str = "claude-parallel") -> None:
        self._tasks = tasks
        self._concurrency = concurrency
        self._title = title
        self._states: dict[str, _TaskState] = {
            t.id: _TaskState(task_id=t.id) for t in tasks
        }
        self._lock = threading.Lock()
        self._console = Console()
        self._live: Optional[Live] = None
        self._ticker_thread: Optional[threading.Thread] = None
        self._running = False
        self._plain = not sys.stdout.isatty()

        self._progress = Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=30),
            TextColumn("{task.completed}/{task.total}"),
            console=self._console,
            transient=True,
        )
        self._progress_task_id: Optional[TaskID] = None

    def update(self, task_id: str, status: TaskStatus, detail: str = "") -> None:
        with self._lock:
            state = self._states.get(task_id)
            if state is None:
                return
            state.status = status
            state.detail = detail
            if status == TaskStatus.RUNNING and state.started_at is None:
                state.started_at = time.monotonic()
            if self._plain:
                icon, _ = _STATUS_STYLE.get(status, ("?", "white"))
                elapsed = f" ({state.elapsed:.1f}s)" if state.elapsed else ""
                detail_str = f" — {detail}" if detail else ""
                print(f"[{icon} {status.value.upper()}] {task_id}{elapsed}{detail_str}")

    def _build_table(self) -> Table:
        with self._lock:
            states = list(self._states.values())

        done = sum(1 for s in states if s.status in (TaskStatus.SUCCESS, TaskStatus.FAILED))
        running = sum(1 for s in states if s.status == TaskStatus.RUNNING)
        pending = sum(1 for s in states if s.status == TaskStatus.PENDING)

        table = Table(
            show_header=True,
            header_style="bold",
            title=f"[bold]{self._title}[/bold]  •  {len(states)} tasks  •  concurrency={self._concurrency}",
            expand=True,
        )
        table.add_column("Task ID", style="white", no_wrap=True, min_width=20)
        table.add_column("Status", min_width=12)
        table.add_column("Time", min_width=7, justify="right")
        table.add_column("Detail", style="dim")

        now = time.monotonic()
        for state in states:
            icon, style = _STATUS_STYLE.get(state.status, ("?", "white"))
            status_text = Text(f"{icon} {state.status.value.upper()}", style=style)
            elapsed = now - state.started_at if state.started_at else 0.0
            time_str = f"{elapsed:.1f}s" if state.started_at else "-"
            table.add_row(state.task_id, status_text, time_str, state.detail)

        # Footer progress bar row via separate Progress widget handled outside
        if self._progress_task_id is not None:
            self._progress.update(
                self._progress_task_id,
                completed=done,
                description=f"[cyan]{running} running[/cyan]  [dim]{pending} pending[/dim]",
            )

        return table

    def _ticker(self) -> None:
        while self._running:
            if self._live and not self._plain:
                self._live.update(self._build_table())
            time.sleep(0.3)

    def __enter__(self) -> "ParallelProgress":
        if self._plain:
            return self
        self._progress_task_id = self._progress.add_task(
            "progress", total=len(self._tasks)
        )
        self._live = Live(
            self._build_table(),
            console=self._console,
            refresh_per_second=4,
            transient=False,
        )
        self._live.__enter__()
        self._running = True
        self._ticker_thread = threading.Thread(target=self._ticker, daemon=True)
        self._ticker_thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._running = False
        if self._ticker_thread:
            self._ticker_thread.join(timeout=1.0)
        if self._live:
            self._live.update(self._build_table())
            self._live.__exit__(*args)

    def print_final_summary(self, results: list) -> None:
        from claude_parallel.models.task import TaskResult
        success = sum(1 for r in results if r and r.status == TaskStatus.SUCCESS)
        failed = sum(1 for r in results if r and r.status == TaskStatus.FAILED)
        retried = sum(1 for r in results if r and r.attempt > 1)
        self._console.print()
        self._console.rule("[bold]Run complete[/bold]")
        self._console.print(f"  [green]✓ Success:[/green] {success}")
        if failed:
            self._console.print(f"  [red]✗ Failed:[/red]  {failed}")
        if retried:
            self._console.print(f"  [yellow]↻ Retried:[/yellow] {retried}")
