"""
orchestration/parallel.py
──────────────────────────
Parallel Orchestration Pattern

Multiple subtasks run simultaneously and their results are merged.
Dramatically faster for independent workstreams.

Pattern visual:
  Research A ─┐
  Research B ─┤→ Merge → Synthesise → Output
  Research C ─┘

In one story, sequential competitor research took 7.5 min; parallel
took 95 seconds. Same quality, transformatively different experience.

Use when:
  - Subtasks are independent
  - Speed matters
  - Multiple sources need to be queried simultaneously
  - Competitive analysis across N companies
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable


# ── Task definition ───────────────────────────────────────────────────────────

@dataclass
class ParallelTask:
    name: str
    fn: Callable[..., Awaitable[Any]]
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    description: str = ""


@dataclass
class TaskResult:
    task_name: str
    success: bool
    output: Any
    duration_s: float
    error: str | None = None


@dataclass
class ParallelRunResult:
    task_results: list[TaskResult] = field(default_factory=list)
    merged_output: Any = None
    total_duration_s: float = 0.0
    sequential_equivalent_s: float = 0.0

    @property
    def speedup(self) -> float:
        """How much faster parallel was vs sequential."""
        if self.total_duration_s <= 0:
            return 1.0
        return round(self.sequential_equivalent_s / self.total_duration_s, 1)

    @property
    def successful_results(self) -> list[TaskResult]:
        return [r for r in self.task_results if r.success]

    @property
    def failed_results(self) -> list[TaskResult]:
        return [r for r in self.task_results if not r.success]


# ── Orchestrator ──────────────────────────────────────────────────────────────

class ParallelOrchestrator:
    """
    Runs all tasks concurrently using asyncio.gather.

    A merge_fn is called after all tasks complete to synthesise results.
    Without a merge_fn, returns the raw list of task outputs.
    """

    def __init__(
        self,
        tasks: list[ParallelTask],
        merge_fn: Callable[[list[TaskResult]], Any] | None = None,
        fail_fast: bool = False,
        verbose: bool = True,
    ):
        self.tasks = tasks
        self.merge_fn = merge_fn or (lambda results: [r.output for r in results if r.success])
        self.fail_fast = fail_fast
        self.verbose = verbose

    async def run(self) -> ParallelRunResult:
        """Execute all tasks concurrently. Merge results when all complete."""
        result = ParallelRunResult()

        if self.verbose:
            print(f"\n[Parallel] Launching {len(self.tasks)} concurrent tasks")
            for t in self.tasks:
                print(f"  ⟳ {t.name}")

        start = time.monotonic()

        # Run all tasks concurrently
        coros = [self._run_task(task) for task in self.tasks]
        if self.fail_fast:
            task_results = await asyncio.gather(*coros)
        else:
            task_results = await asyncio.gather(*coros, return_exceptions=False)

        result.total_duration_s = round(time.monotonic() - start, 2)
        result.task_results = list(task_results)
        result.sequential_equivalent_s = round(sum(r.duration_s for r in result.task_results), 2)

        if self.verbose:
            print(f"\n[Parallel] All tasks complete in {result.total_duration_s:.2f}s")
            print(f"  Speedup vs sequential: {result.speedup}x")
            for r in result.task_results:
                icon = "✓" if r.success else "✗"
                print(f"  {icon} {r.task_name} ({r.duration_s:.2f}s)")

        # Merge step
        result.merged_output = self.merge_fn(result.task_results)

        return result

    async def _run_task(self, task: ParallelTask) -> TaskResult:
        start = time.monotonic()
        try:
            output = await task.fn(*task.args, **task.kwargs)
            duration = time.monotonic() - start
            return TaskResult(
                task_name=task.name,
                success=True,
                output=output,
                duration_s=round(duration, 2),
            )
        except Exception as e:
            duration = time.monotonic() - start
            return TaskResult(
                task_name=task.name,
                success=False,
                output=None,
                duration_s=round(duration, 2),
                error=str(e),
            )
