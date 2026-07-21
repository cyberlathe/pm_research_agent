#!/usr/bin/env python3
"""
examples/run_orchestration_demo.py
────────────────────────────────────
stration patterns demonstrated.

  1. Sequential   — steps in strict order
  2. Parallel     — tasks run concurrently, merge at end
  3. Hierarchical — orchestrator delegates to sub-agents
  4. Event-driven — trigger → process → sleep

The demo uses simulated tasks so no API keys are needed.
"""

import asyncio
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from orchestration.sequential import SequentialOrchestrator, Step
from orchestration.parallel import ParallelOrchestrator, ParallelTask
from orchestration.hierarchical import (
    HierarchicalOrchestrator, SubAgentTask,
    EventDrivenOrchestrator, Event,
)


# ── Simulated task functions ──────────────────────────────────────────────────

async def fake_gather(prev): await asyncio.sleep(0.3); return {"data": "gathered", "prev": prev}
async def fake_analyse(prev): await asyncio.sleep(0.2); return {"analysis": "done", "from": prev}
async def fake_draft(prev): await asyncio.sleep(0.2); return {"draft": "written", "analysis": prev}
async def fake_review(prev): await asyncio.sleep(0.1); return {"reviewed": True, "draft": prev}
async def fake_publish(prev): await asyncio.sleep(0.1); return {"published": True}

async def fake_research_a(): await asyncio.sleep(0.5); return {"source": "A", "result": "data_a"}
async def fake_research_b(): await asyncio.sleep(0.4); return {"source": "B", "result": "data_b"}
async def fake_research_c(): await asyncio.sleep(0.6); return {"source": "C", "result": "data_c"}


# ── 1. Sequential Demo ────────────────────────────────────────────────────────

async def demo_sequential():
    print("\n" + "═" * 65)
    print("  PATTERN 1: SEQUENTIAL")
    print("  Gather → Analyse → Draft → Review → Publish")
    print("═" * 65)
    print("  Each step waits for the previous to complete.")
    print("  Use when: order matters, audit trail needed, linear workflow.\n")

    orchestrator = SequentialOrchestrator(
        steps=[
            Step("Gather",  fake_gather,  description="Collect all research data"),
            Step("Analyse", fake_analyse, description="Identify patterns and gaps"),
            Step("Draft",   fake_draft,   description="Write the brief"),
            Step("Review",  fake_review,  description="HITL: PM reviews draft"),
            Step("Publish", fake_publish, description="Create Notion page"),
        ],
        verbose=True,
    )

    start = time.monotonic()
    result = await orchestrator.run(initial_input={"request": "Research Salesforce"})
    elapsed = time.monotonic() - start

    print(f"\n  Result: success={result.success}, total={elapsed:.2f}s")
    print(f"  Steps completed: {' → '.join(s.step_name for s in result.steps)}")


# ── 2. Parallel Demo ──────────────────────────────────────────────────────────

async def demo_parallel():
    print("\n" + "═" * 65)
    print("  PATTERN 2: PARALLEL")
    print("  Research A ─┐")
    print("  Research B ─┤→ Merge → Output")
    print("  Research C ─┘")
    print("═" * 65)
    print("  All research tasks run simultaneously.")
    print("  Use when: tasks are independent, speed matters.\n")

    tasks = [
        ParallelTask("Research Web",    fake_research_a),
        ParallelTask("Research Slack",  fake_research_b),
        ParallelTask("Research Notion", fake_research_c),
    ]

    def merge(results):
        return {"merged": [r.output for r in results if r.success]}

    orchestrator = ParallelOrchestrator(tasks=tasks, merge_fn=merge, verbose=True)
    result = await orchestrator.run()

    print(f"\n  Result: {len(result.successful_results)}/{len(result.task_results)} tasks succeeded")
    print(f"  Speedup vs sequential: {result.speedup}x")
    print(f"  Would have taken {result.sequential_equivalent_s:.2f}s sequentially, "
          f"took {result.total_duration_s:.2f}s in parallel")


# ── 3. Hierarchical Demo ──────────────────────────────────────────────────────

async def demo_hierarchical():
    print("\n" + "═" * 65)
    print("  PATTERN 3: HIERARCHICAL")
    print("  Orchestrator")
    print("  ├─ Research Agent")
    print("  ├─ Analysis Agent")
    print("  └─ Writing Agent")
    print("═" * 65)
    print("  Orchestrator plans → delegates → synthesises.")
    print("  Use when: domain specialisation, different tool access per step.\n")

    async def research_agent(data): await asyncio.sleep(0.4); return {"research": f"findings for {data}"}
    async def analysis_agent(data): await asyncio.sleep(0.3); return {"analysis": f"insights from {data}"}
    async def writing_agent(data): await asyncio.sleep(0.2); return {"draft": f"brief based on {data}"}

    async def planner(goal: str) -> list[SubAgentTask]:
        """Orchestrator decides what to delegate."""
        print(f"  [Orchestrator] Planning sub-agents for goal: {goal}")
        return [
            SubAgentTask("Research Phase", research_agent, goal, specialisation="research"),
            SubAgentTask("Analysis Phase", analysis_agent, goal, specialisation="analysis"),
            SubAgentTask("Writing Phase",  writing_agent,  goal, specialisation="writing"),
        ]

    async def synthesiser(results) -> dict:
        """Orchestrator merges sub-agent outputs."""
        combined = {r.specialisation: r.output for r in results if r.success}
        return {"final_output": combined, "sub_agents_used": len(results)}

    orchestrator = HierarchicalOrchestrator(
        plan_fn=planner,
        synthesise_fn=synthesiser,
        run_parallel=True,
        verbose=True,
    )

    result = await orchestrator.run(goal="Competitive research for Q3 2024")
    print(f"\n  Result: success={result.success}, duration={result.total_duration_s:.2f}s")
    print(f"  Sub-agents: {[r.specialisation for r in result.sub_agent_results]}")


# ── 4. Event-Driven Demo ──────────────────────────────────────────────────────

async def demo_event_driven():
    print("\n" + "═" * 65)
    print("  PATTERN 4: EVENT-DRIVEN")
    print("  Trigger (new Jira ticket)")
    print("  ↓")
    print("  Agent wakes → processes → posts to Slack")
    print("  ↓")
    print("  Returns to sleep")
    print("═" * 65)
    print("  Agent reacts to external events.")
    print("  Use when: monitoring, alerts, scheduled reporting.\n")

    # Simulate a stream of 4 events then None (exhausted)
    events = [
        Event("new_jira_ticket", {"ticket": "PROD-1302", "competitor": "Salesforce"}, "Jira"),
        Event("new_slack_mention", {"channel": "#sales", "text": "competitor lost deal"}, "Slack"),
        Event("scheduled_report", {"report_type": "weekly_competitive"}, "Cron"),
        Event("unknown_event_type", {}, "Unknown"),   # No handler — skipped
    ]
    event_iter = iter(events)

    async def event_source() -> Event | None:
        try:
            return next(event_iter)
        except StopIteration:
            return None

    async def handle_jira(event: Event):
        await asyncio.sleep(0.2)
        return f"Processed Jira ticket {event.payload.get('ticket')}"

    async def handle_slack(event: Event):
        await asyncio.sleep(0.15)
        return f"Indexed Slack mention from {event.source}"

    async def handle_report(event: Event):
        await asyncio.sleep(0.3)
        return f"Generated {event.payload.get('report_type')} report"

    orchestrator = (
        EventDrivenOrchestrator(verbose=True)
        .on("new_jira_ticket",  handle_jira)
        .on("new_slack_mention", handle_slack)
        .on("scheduled_report", handle_report)
    )

    results = await orchestrator.run_from_queue(event_source)
    print(f"\n  Events processed: {sum(1 for r in results if r.success)}/{len(results)}")
    for r in results:
        icon = "✓" if r.success else "✗"
        print(f"    {icon} {r.event.event_type} ({r.duration_s:.2f}s)")


# ── Main ──────────────────────────────────────────────────────────────────────

async def main():
    await demo_sequential()
    await demo_parallel()
    await demo_hierarchical()
    await demo_event_driven()

    print("\n" + "═" * 65)
    print("  All four orchestration patterns demonstrated.")
    print("  Real workflows often combine patterns.")
    print("  The PM Research Agent uses sequential outer + parallel inner.")
    print("═" * 65 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
