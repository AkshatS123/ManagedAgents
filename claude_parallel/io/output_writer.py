from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from claude_parallel.models.task import TaskResult, TaskSpec, TaskStatus


class OutputWriter:
    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def write_task_result(self, result: TaskResult, task: TaskSpec) -> Path:
        duration_str = f"{result.duration_seconds:.1f}s" if result.duration_seconds is not None else "-"
        frontmatter_lines = [
            "---",
            f"task_id: {result.task_id}",
            f"status: {result.status.value}",
            f"duration: {duration_str}",
            f"session_id: {result.session_id or '-'}",
            f"attempt: {result.attempt}",
        ]
        if result.error:
            frontmatter_lines.append(f"error: {result.error}")
        if result.metadata:
            for k, v in result.metadata.items():
                frontmatter_lines.append(f"{k}: {v}")
        frontmatter_lines.append("---")
        frontmatter = "\n".join(frontmatter_lines)

        content = f"{frontmatter}\n\n{result.output}"
        out_path = self.output_dir / f"{result.task_id}.md"
        out_path.write_text(content, encoding="utf-8")
        return out_path

    def write_summary(
        self,
        results: list[TaskResult],
        tasks: list[TaskSpec],
        run_meta: dict,
    ) -> Path:
        task_map = {t.id: t for t in tasks}
        totals: dict[str, int] = {"success": 0, "failed": 0, "retried": 0}
        task_summaries = []

        for r in results:
            if r is None:
                continue
            if r.status == TaskStatus.SUCCESS:
                totals["success"] += 1
            elif r.status == TaskStatus.FAILED:
                totals["failed"] += 1
            if r.attempt > 1:
                totals["retried"] += 1

            task_summaries.append({
                "id": r.task_id,
                "status": r.status.value,
                "duration_seconds": round(r.duration_seconds, 2) if r.duration_seconds else None,
                "attempt": r.attempt,
                "session_id": r.session_id,
                "error": r.error,
                "output_file": f"{r.task_id}.md",
                "metadata": task_map.get(r.task_id, TaskSpec(id=r.task_id, prompt="")).metadata,
            })

        summary = {
            **run_meta,
            "totals": totals,
            "tasks": task_summaries,
        }

        out_path = self.output_dir / "summary.json"
        out_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        return out_path

    def build_run_meta(
        self,
        agent_id: str,
        env_id: str,
        concurrency: int,
        started_at: datetime,
        finished_at: Optional[datetime] = None,
    ) -> dict:
        now = finished_at or datetime.now(timezone.utc)
        run_id = f"run-{started_at.strftime('%Y%m%d-%H%M%S')}"
        return {
            "run_id": run_id,
            "started_at": started_at.isoformat(),
            "finished_at": now.isoformat(),
            "total_duration_seconds": round((now - started_at).total_seconds(), 2),
            "agent_id": agent_id,
            "env_id": env_id,
            "concurrency": concurrency,
        }
