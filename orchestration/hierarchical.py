"""
orchestration/hierarchical.py  +  event_driven.py  (combined)
──────────────────────────────────────────────────────────────
Hierarchical and Event-Driven Orchestration Patterns

HIERARCHICAL:
  Orchestrator agent plans and delegates to specialist sub-agents.
  Pattern visual:
    Orchestrator
    ├─ Research Agent
    ├─ Analysis Agent
    └─ Writing Agent

  Use when:
    - Tasks require domain specialisation
    - Different steps need different tool access
    - A single agent's context window isn't large enough
    - Building level-5 multi-agent systems

EVENT-DRIVEN:
  Agent sleeps until triggered by an external signal, runs its workflow,
  returns to waiting.
  Pattern visual:
    Trigger (new Jira ticket)
    ↓
    Agent wakes → processes → posts to Slack
    ↓
    Returns to sleep

  Use when:
    - Monitoring systems
    - Notifications and alerts
    - Scheduled reporting
    - Any workflow that starts "when X happens"
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable


# ═══════════════════════════════════════════════════════════════════
# HIERARCHICAL ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════

@dataclass
class SubAgentTask:
    """A unit of work delegated to a specialist sub-agent."""
    name: str
    agent_fn: Callable[..., Awaitable[Any]]
    input_data: Any = None
    specialisation: str = ""      # e.g. "research", "analysis", "writing"


@dataclass
class SubAgentResult:
    task_name: str
    specialisation: str
    success: bool
    output: Any
    duration_s: float
    error: str | None = None


@dataclass
class HierarchicalRunResult:
    sub_agent_results: list[SubAgentResult] = field(default_factory=list)
    orchestrator_synthesis: Any = None
    total_duration_s: float = 0.0

    @property
    def success(self) -> bool:
        return all(r.success for r in self.sub_agent_results)


class HierarchicalOrchestrator:
    """
    Orchestrator → sub-agents architecture.

    The orchestrator's plan_fn receives the initial goal and returns a list
    of SubAgentTask objects. Sub-agents run (optionally in parallel).
    The orchestrator's synthesise_fn merges all sub-agent outputs.
    """

    def __init__(
        self,
        plan_fn: Callable[[Any], Awaitable[list[SubAgentTask]]],
        synthesise_fn: Callable[[list[SubAgentResult]], Awaitable[Any]],
        run_parallel: bool = True,
        verbose: bool = True,
    ):
        self.plan_fn = plan_fn
        self.synthesise_fn = synthesise_fn
        self.run_parallel = run_parallel
        self.verbose = verbose

    async def run(self, goal: Any) -> HierarchicalRunResult:
        result = HierarchicalRunResult()
        overall_start = time.monotonic()

        if self.verbose:
            print(f"\n[Hierarchical] Orchestrator planning for goal: {goal}")

        # Step 1: Orchestrator plans the sub-agent assignments
        tasks = await self.plan_fn(goal)

        if self.verbose:
            print(f"[Hierarchical] Delegating to {len(tasks)} sub-agents:")
            for t in tasks:
                print(f"  ⟳ [{t.specialisation}] {t.name}")

        # Step 2: Execute sub-agents
        if self.run_parallel:
            coros = [self._run_sub_agent(t) for t in tasks]
            sub_results = list(await asyncio.gather(*coros))
        else:
            sub_results = []
            for task in tasks:
                sub_results.append(await self._run_sub_agent(task))

        result.sub_agent_results = sub_results

        if self.verbose:
            print(f"\n[Hierarchical] Sub-agents complete. Synthesising...")

        # Step 3: Orchestrator synthesises
        result.orchestrator_synthesis = await self.synthesise_fn(sub_results)
        result.total_duration_s = round(time.monotonic() - overall_start, 2)

        if self.verbose:
            print(f"[Hierarchical] Done in {result.total_duration_s:.2f}s")

        return result

    async def _run_sub_agent(self, task: SubAgentTask) -> SubAgentResult:
        start = time.monotonic()
        try:
            output = await task.agent_fn(task.input_data)
            return SubAgentResult(
                task_name=task.name,
                specialisation=task.specialisation,
                success=True,
                output=output,
                duration_s=round(time.monotonic() - start, 2),
            )
        except Exception as e:
            return SubAgentResult(
                task_name=task.name,
                specialisation=task.specialisation,
                success=False,
                output=None,
                duration_s=round(time.monotonic() - start, 2),
                error=str(e),
            )


# ═══════════════════════════════════════════════════════════════════
# EVENT-DRIVEN ORCHESTRATION
# ═══════════════════════════════════════════════════════════════════

@dataclass
class Event:
    """An external signal that wakes the event-driven agent."""
    event_type: str
    payload: Any = None
    source: str = ""
    timestamp: float = field(default_factory=time.time)


@dataclass
class EventHandlerResult:
    event: Event
    success: bool
    output: Any
    duration_s: float
    error: str | None = None


class EventDrivenOrchestrator:
    """
    Trigger → process → sleep cycle.

    Register handlers for specific event types. The orchestrator polls
    an async event source and dispatches to the appropriate handler.

    In production this would subscribe to Slack webhooks, Jira webhooks,
    scheduled cron triggers, etc.
    """

    def __init__(self, verbose: bool = True):
        self._handlers: dict[str, Callable[[Event], Awaitable[Any]]] = {}
        self._history: list[EventHandlerResult] = []
        self._running = False
        self.verbose = verbose

    def on(
        self,
        event_type: str,
        handler: Callable[[Event], Awaitable[Any]],
    ) -> "EventDrivenOrchestrator":
        """Register a handler for an event type."""
        self._handlers[event_type] = handler
        return self

    async def dispatch(self, event: Event) -> EventHandlerResult:
        """Process a single event. Returns the handler result."""
        handler = self._handlers.get(event.event_type)
        if not handler:
            if self.verbose:
                print(f"[EventDriven] No handler for event type: {event.event_type}")
            return EventHandlerResult(
                event=event,
                success=False,
                output=None,
                duration_s=0.0,
                error=f"No handler registered for event type '{event.event_type}'",
            )

        if self.verbose:
            print(f"\n[EventDriven] ⚡ Trigger: {event.event_type} from {event.source or 'unknown'}")

        start = time.monotonic()
        try:
            output = await handler(event)
            duration = time.monotonic() - start
            result = EventHandlerResult(
                event=event, success=True, output=output, duration_s=round(duration, 2)
            )
            if self.verbose:
                print(f"[EventDriven] ✓ Handled in {duration:.2f}s → returning to sleep")
        except Exception as e:
            duration = time.monotonic() - start
            result = EventHandlerResult(
                event=event, success=False, output=None,
                duration_s=round(duration, 2), error=str(e)
            )
            if self.verbose:
                print(f"[EventDriven] ✗ Handler failed: {e}")

        self._history.append(result)
        return result

    async def run_from_queue(
        self,
        event_source: Callable[[], Awaitable[Event | None]],
        max_events: int | None = None,
    ) -> list[EventHandlerResult]:
        """
        Poll an async event source until it returns None or max_events is reached.
        In production, replace this with a real subscription (websocket, webhook, etc.)
        """
        self._running = True
        results: list[EventHandlerResult] = []
        count = 0

        if self.verbose:
            print("[EventDriven] Agent is listening for events...")

        while self._running:
            event = await event_source()
            if event is None:
                if self.verbose:
                    print("[EventDriven] Event source exhausted. Shutting down.")
                break

            result = await self.dispatch(event)
            results.append(result)
            count += 1

            if max_events and count >= max_events:
                if self.verbose:
                    print(f"[EventDriven] Reached max_events={max_events}. Stopping.")
                break

        self._running = False
        return results

    def stop(self) -> None:
        self._running = False

    @property
    def history(self) -> list[EventHandlerResult]:
        return self._history.copy()
