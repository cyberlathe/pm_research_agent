"""
agents/autonomy.py
──────────────────
The Autonomy Ladder

Implements the 5-level autonomy ladder as both a data model and an
interactive assessor that places a given workflow on the ladder based on
three placement questions:
  1. What's the blast radius of a mistake?
  2. Is the workflow reversible?
  3. How measurable is success?
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Callable


# ── Autonomy Levels ───────────────────────────────────────────────────────────

class AutonomyLevel(IntEnum):
    REACTIVE_RESPONDER     = 1
    CONVERSATIONAL         = 2
    TOOL_USING_ASSISTANT   = 3
    AUTONOMOUS_AGENT       = 4   # ← enterprise sweet spot
    MULTI_AGENT_SYSTEM     = 5


@dataclass
class LadderRung:
    level: AutonomyLevel
    name: str
    description: str
    design_when: str
    risk: str
    blast_radius: str
    is_enterprise_sweet_spot: bool = False


LADDER: list[LadderRung] = [
    LadderRung(
        level=AutonomyLevel.REACTIVE_RESPONDER,
        name="Reactive Responder",
        description=(
            "Answers questions on demand. No tools, no memory, no planning. "
            "Equivalent to a search engine with better prose."
        ),
        design_when="FAQ bots, knowledge assistants, simple Q&A over a document corpus",
        risk="Low",
        blast_radius="None",
    ),
    LadderRung(
        level=AutonomyLevel.CONVERSATIONAL,
        name="Conversational Assistant",
        description=(
            "Multi-turn memory within a session. Tracks context, handles follow-ups. "
            "Still fully reactive — acts only when told."
        ),
        design_when="Customer support, interview prep, code review companion",
        risk="Low",
        blast_radius="Wrong answer, never wrong action",
    ),
    LadderRung(
        level=AutonomyLevel.TOOL_USING_ASSISTANT,
        name="Tool-Using Assistant",
        description=(
            "Can call external tools — but only when the human explicitly asks. "
            "The human still drives every step. Reach without initiative."
        ),
        design_when="Research assistants, data lookup tools, report generators with human-directed queries",
        risk="Medium",
        blast_radius="Tool misuse, data exposure",
    ),
    LadderRung(
        level=AutonomyLevel.AUTONOMOUS_AGENT,
        name="Autonomous Agent ← enterprise sweet spot",
        description=(
            "Given a goal, not a task. Plans its own steps, decides which tools "
            "to use, self-corrects, asks for human review at defined checkpoints. "
            "This is where real productivity transformation lives — and where "
            "design rigour earns its keep."
        ),
        design_when=(
            "Product research, competitive analysis, automated reporting, "
            "ticket triage, onboarding flows"
        ),
        risk="High",
        blast_radius="Scales with tool permissions — design these carefully",
        is_enterprise_sweet_spot=True,
    ),
    LadderRung(
        level=AutonomyLevel.MULTI_AGENT_SYSTEM,
        name="Multi-Agent System",
        description=(
            "Orchestrator delegates to specialist sub-agents. Emergent behaviours "
            "possible. Oversight must be architectural. Not the right starting point "
            "for most enterprise deployments — earn it from level 4 first."
        ),
        design_when=(
            "Complex cross-domain workflows, software engineering pipelines, "
            "research synthesis at scale"
        ),
        risk="Very High",
        blast_radius="Compound — errors in one agent propagate to others",
    ),
]

LADDER_BY_LEVEL: dict[int, LadderRung] = {r.level: r for r in LADDER}


# ── Blast Radius Score ────────────────────────────────────────────────────────

class BlastRadius(IntEnum):
    NONE   = 0   # No possible external harm
    LOW    = 1   # Wrong text answer, easily corrected
    MEDIUM = 2   # Data exposure or tool misuse
    HIGH   = 3   # Embarrassment, misinformation, financial error
    SEVERE = 4   # Irreversible, regulatory, or wide distribution


# ── Assessor ──────────────────────────────────────────────────────────────────

@dataclass
class AssessmentResult:
    recommended_level: AutonomyLevel
    rung: LadderRung
    reasoning: list[str]
    blast_radius: BlastRadius
    is_reversible: bool
    is_measurable: bool
    notes: list[str] = field(default_factory=list)


def assess_autonomy_level(
    blast_radius: BlastRadius,
    is_reversible: bool,
    is_measurable: bool,
    has_external_writes: bool = False,
    has_multiple_tools: bool = False,
) -> AssessmentResult:
    """
    Apply the three placement questions to recommend an
    autonomy level.

    Parameters
    ----------
    blast_radius      : How bad is the worst-case mistake?
    is_reversible     : Can all agent actions be undone?
    is_measurable     : Is success precisely measurable (not just "good output")?
    has_external_writes : Does the agent write to external systems?
    has_multiple_tools  : Does the agent use 3+ tools?
    """
    reasoning: list[str] = []
    notes: list[str] = []

    # Start at level 3 (tool-using) if tools are involved
    base_level = AutonomyLevel.TOOL_USING_ASSISTANT if has_multiple_tools else AutonomyLevel.CONVERSATIONAL

    # Adjust upward if measurable and reversible
    if is_measurable and is_reversible and blast_radius <= BlastRadius.MEDIUM:
        recommended = AutonomyLevel.AUTONOMOUS_AGENT
        reasoning.append(
            "Success is measurable and actions are reversible → safe to grant goal-level autonomy."
        )

    # Keep at tool-using if blast radius is high but measurable
    elif is_measurable and not is_reversible:
        recommended = AutonomyLevel.TOOL_USING_ASSISTANT
        reasoning.append(
            "Actions are not fully reversible → keep human in the driver's seat (Level 3). "
            "Add HITL gates before any irreversible action."
        )
        notes.append(
            "Consider promoting to level 4 once HITL gates are validated across multiple runs and required risk-based thresholds, adversarial test cases runs approval quality are satisfied."
        )

    # Stay conversational if blast radius is severe
    elif blast_radius >= BlastRadius.SEVERE:
        recommended = AutonomyLevel.CONVERSATIONAL
        reasoning.append(
            "Blast radius is severe → human must approve every consequential action. "
            "Level 2 with explicit tool invocation."
        )

    else:
        recommended = base_level
        reasoning.append(
            f"Default placement at Level {base_level} based on tool complexity and risk profile."
        )

    # External writes always warrant a note about HITL
    if has_external_writes:
        notes.append(
            "Agent has external write access — design explicit HITL gates for "
            "all write operations, regardless of autonomy level."
        )

    # Multi-agent warning
    if recommended == AutonomyLevel.AUTONOMOUS_AGENT and blast_radius >= BlastRadius.HIGH:
        notes.append(
            "High blast radius at Level 4: start with staged rollout. "
            "Run first 10 outputs with full HITL, then move to spot-checks."
        )

    rung = LADDER_BY_LEVEL[recommended]
    return AssessmentResult(
        recommended_level=recommended,
        rung=rung,
        reasoning=reasoning,
        blast_radius=blast_radius,
        is_reversible=is_reversible,
        is_measurable=is_measurable,
        notes=notes,
    )


# ── Pretty Print ──────────────────────────────────────────────────────────────

def print_ladder(highlight_level: AutonomyLevel | None = None) -> None:
    """Print the autonomy ladder, optionally highlighting a level."""
    print("\n" + "═" * 65)
    print("  THE AUTONOMY LADDER")
    print("═" * 65)
    for rung in LADDER:
        marker = "►" if rung.level == highlight_level else " "
        sweet_spot = " ★ ENTERPRISE SWEET SPOT" if rung.is_enterprise_sweet_spot else ""
        print(f"\n{marker} Level {rung.level}: {rung.name}{sweet_spot}")
        print(f"  {rung.description}")
        print(f"  Use when: {rung.design_when}")
        print(f"  Risk: {rung.risk}  |  Blast radius: {rung.blast_radius}")
    print("\n" + "═" * 65 + "\n")


def print_assessment(result: AssessmentResult) -> None:
    """Print an autonomy assessment result."""
    print("\n" + "─" * 65)
    print("  AUTONOMY ASSESSMENT RESULT")
    print("─" * 65)
    print(f"  Recommended Level : {result.recommended_level} — {result.rung.name}")
    print(f"  Blast Radius      : {result.blast_radius.name}")
    print(f"  Reversible        : {'Yes' if result.is_reversible else 'No'}")
    print(f"  Measurable        : {'Yes' if result.is_measurable else 'No'}")
    print("\n  Reasoning:")
    for r in result.reasoning:
        print(f"    • {r}")
    if result.notes:
        print("\n  Design Notes:")
        for n in result.notes:
            print(f"    ⚠ {n}")
    print("─" * 65 + "\n")
