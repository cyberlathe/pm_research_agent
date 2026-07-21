"""
orchestration/sequential.py
────────────────────────────
Sequential Orchestration Pattern

One step at a time. Step B cannot begin until Step A completes.
The output of each step is the input to the next.

Pattern visual: Gather → Analyse → Draft → Review → Publish

Use when:
  - Steps have dependencies
  - Order matters
  - You need a clear audit trail
  - The workflow is linear by nature
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable


# ── Step definition ───────────────────────────────────────────────────────────

@dataclass
class Step:
    name: str
    fn: Callable[..., Awaitable[Any]]
    description: str = ""
    risk_level: str = "safe"    # "safe" | "careful" | "irreversible"


@dataclass
class StepResult:
    step_name: str
    success: bool
    output: Any
    duration_s: float
    error: str | None = None


@dataclass
class SequentialRunResult:
    steps: list[StepResult] = field(default_factory=list)
    final_output: Any = None
    aborted_at: str | None = None

    @property
    def success(self) -> bool:
        return self.aborted_at is None

    @property
    def total_duration_s(self) -> float:
        return sum(s.duration_s for s in self.steps)


# ── Orchestrator ──────────────────────────────────────────────────────────────

class SequentialOrchestrator:
    """
    Runs a list of steps in strict order.
    Stops on first failure unless continue_on_error=True.

    Implements: Gather → Analyse → Draft → Review → Publish
    """

    def __init__(
        self,
        steps: list[Step],
        continue_on_error: bool = False,
        verbose: bool = True,
    ):
        self.steps = steps
        self.continue_on_error = continue_on_error
        self.verbose = verbose

    async def run(self, initial_input: Any = None) -> SequentialRunResult:
        """
        Execute all steps in order.
        Each step receives the output of the previous step as its first argument.
        """
        result = SequentialRunResult()
        current_input = initial_input

        if self.verbose:
            print(f"\n[Sequential] Starting {len(self.steps)}-step workflow")
            print("  " + " → ".join(s.name for s in self.steps))

        for step in self.steps:
            if self.verbose:
                print(f"\n[Step] {step.name}...")

            start = time.monotonic()
            try:
                output = await step.fn(current_input)
                duration = time.monotonic() - start
                step_result = StepResult(
                    step_name=step.name,
                    success=True,
                    output=output,
                    duration_s=round(duration, 2),
                )
                result.steps.append(step_result)
                current_input = output

                if self.verbose:
                    print(f"  ✓ {step.name} completed in {duration:.2f}s")

            except Exception as e:
                duration = time.monotonic() - start
                step_result = StepResult(
                    step_name=step.name,
                    success=False,
                    output=None,
                    duration_s=round(duration, 2),
                    error=str(e),
                )
                result.steps.append(step_result)

                if self.verbose:
                    print(f"  ✗ {step.name} FAILED: {e}")

                if not self.continue_on_error:
                    result.aborted_at = step.name
                    return result

        result.final_output = current_input

        if self.verbose:
            print(
                f"\n[Sequential] Completed in {result.total_duration_s:.2f}s "
                f"({len(result.steps)}/{len(self.steps)} steps)"
            )

        return result

    def add_step(self, step: Step) -> "SequentialOrchestrator":
        self.steps.append(step)
        return self
