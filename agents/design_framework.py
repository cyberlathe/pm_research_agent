"""
agents/design_framework.py
──────────────────────────
The Five Design Questions

The universal pre-build checklist.  Never skip any of these.

  Q1: What exactly should this agent do — and not do?
  Q2: What is the blast radius if this agent makes a mistake?
  Q3: What does success look like — precisely enough to measure?
  Q4: Which actions are irreversible, and what approval do they need?
  Q5: What orchestration pattern fits the workflow's natural structure?

Usage
-----
    from agents.design_framework import DesignFramework

    df = DesignFramework()
    df.answer_q1(scope="Research competitor pricing", out_of_scope=["customer data", "HR systems"])
    df.answer_q2(blast_radius="Medium-high", mitigation="PM review before distribution")
    ...
    df.print_summary()
    df.validate()
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

OrchestrationPattern = Literal["sequential", "parallel", "hierarchical", "event-driven", "sequential+parallel"]


@dataclass
class Q1Answer:
    """What should the agent do — and not do?"""
    in_scope: list[str]
    out_of_scope: list[str]


@dataclass
class Q2Answer:
    """What is the blast radius?"""
    description: str             # e.g. "Wrong finding reaches CPO in brief"
    level: Literal["none", "low", "medium", "high", "severe"]
    mitigation: str              # e.g. "PM review before distribution"


@dataclass
class Q3Answer:
    """What does success look like — measurably?"""
    description: str
    metrics: list[str]           # e.g. ["PM review < 20 min", "Satisfaction ≥ 4/5"]


@dataclass
class Q4Answer:
    """Which actions are irreversible?"""
    irreversible: list[str]      # actions that cannot be undone
    reversible: list[str]        # actions that can be undone
    approval_map: dict[str, str] # action → required approval


@dataclass
class Q5Answer:
    """What orchestration pattern fits this workflow?"""
    pattern: OrchestrationPattern
    reasoning: str


@dataclass
class DesignFramework:
    """
    Container for all five design question answers.
    Enforces completion and generates the system prompt backbone.
    """

    q1: Q1Answer | None = None
    q2: Q2Answer | None = None
    q3: Q3Answer | None = None
    q4: Q4Answer | None = None
    q5: Q5Answer | None = None

    # ── Answer methods ────────────────────────────────────────────────────────

    def answer_q1(
        self,
        in_scope: list[str] | None = None,
        out_of_scope: list[str] | None = None,
        scope: str | None = None,      # shortcut — single string gets split on ","
    ) -> "DesignFramework":
        """
        Q1: What exactly should this agent do — and not do?
        The scope definition prevents scope creep and constrains the tool catalog.
        """
        if scope and not in_scope:
            in_scope = [s.strip() for s in scope.split(",")]
        self.q1 = Q1Answer(
            in_scope=in_scope or [],
            out_of_scope=out_of_scope or [],
        )
        return self

    def answer_q2(
        self,
        description: str,
        level: Literal["none", "low", "medium", "high", "severe"] = "medium",
        mitigation: str = "",
    ) -> "DesignFramework":
        """
        Q2: What is the blast radius if this agent makes a mistake?
        Determines autonomy level and HITL design.
        """
        self.q2 = Q2Answer(
            description=description,
            level=level,
            mitigation=mitigation,
        )
        return self

    def answer_q3(
        self,
        description: str,
        metrics: list[str] | None = None,
    ) -> "DesignFramework":
        """
        Q3: What does success look like — precisely enough to measure?
        Without this, you can't validate the agent or know when to expand autonomy.
        """
        self.q3 = Q3Answer(
            description=description,
            metrics=metrics or [],
        )
        return self

    def answer_q4(
        self,
        irreversible: list[str] | None = None,
        reversible: list[str] | None = None,
        approval_map: dict[str, str] | None = None,
    ) -> "DesignFramework":
        """
        Q4: Which actions are irreversible, and what approval do they need?
        Maps directly to HITL checkpoint design.
        """
        self.q4 = Q4Answer(
            irreversible=irreversible or [],
            reversible=reversible or [],
            approval_map=approval_map or {},
        )
        return self

    def answer_q5(
        self,
        pattern: OrchestrationPattern,
        reasoning: str = "",
    ) -> "DesignFramework":
        """
        Q5: What orchestration pattern fits the workflow's natural structure?
        Forcing sequential onto a parallel workflow is one of the most common
        performance problems in agent design.
        """
        self.q5 = Q5Answer(pattern=pattern, reasoning=reasoning)
        return self

    # ── Validation ────────────────────────────────────────────────────────────

    def validate(self) -> tuple[bool, list[str]]:
        """
        Returns (all_answered: bool, missing_questions: list[str]).
        Never skip any question — the ones that feel obvious are often
        the ones that cause production incidents.
        """
        missing = []
        if not self.q1:
            missing.append("Q1: Scope definition (what to do and NOT do)")
        elif not self.q1.out_of_scope:
            missing.append("Q1: out_of_scope is empty — the 'not do' is as important as the 'do'")

        if not self.q2:
            missing.append("Q2: Blast radius assessment")

        if not self.q3:
            missing.append("Q3: Success definition with measurable metrics")
        elif not self.q3.metrics:
            missing.append("Q3: No measurable metrics defined — how will you know the agent is working?")

        if not self.q4:
            missing.append("Q4: Irreversible action map")
        elif self.q4.irreversible and not self.q4.approval_map:
            missing.append("Q4: Irreversible actions listed but no approval map defined")

        if not self.q5:
            missing.append("Q5: Orchestration pattern selection")

        return len(missing) == 0, missing

    def suggested_hitl_gates(self) -> list[dict]:
        """Derive recommended HITL gates from Q4 answers."""
        if not self.q4:
            return []
        gates = []
        for action in self.q4.irreversible:
            approval = self.q4.approval_map.get(action, "explicit human confirmation")
            gates.append({
                "action": action,
                "gate_type": "pre-action approval",
                "required_approval": approval,
                "reversible": False,
            })
        for action in self.q4.reversible:
            approval = self.q4.approval_map.get(action, "optional review")
            gates.append({
                "action": action,
                "gate_type": "output review",
                "required_approval": approval,
                "reversible": True,
            })
        return gates

    def suggested_autonomy_level(self) -> int:
        """Suggest an autonomy level (1-5) based on Q2 and Q4 answers."""
        if not self.q2 or not self.q4:
            return 3  # Default: tool-using assistant
        blast_map = {"none": 1, "low": 2, "medium": 3, "high": 4, "severe": 5}
        blast = blast_map.get(self.q2.level, 3)
        has_irreversible = bool(self.q4.irreversible)

        if blast >= 4:
            return 3  # High blast radius → human-directed (Level 3)
        elif blast >= 3 and has_irreversible:
            return 4  # Medium-high with HITL gates → autonomous with checkpoints (Level 4)
        elif blast <= 2:
            return 4  # Low risk → autonomous is fine
        else:
            return 4  # Default enterprise sweet spot

    # ── Print Summary ─────────────────────────────────────────────────────────

    def print_summary(self) -> None:
        """Print a formatted summary of all five design questions."""
        ok, missing = self.validate()

        print("\n" + "═" * 65)
        print("  AGENT DESIGN FRAMEWORK")
        print("═" * 65)

        print("\n  Q1 — SCOPE")
        if self.q1:
            print("    In scope:")
            for item in self.q1.in_scope:
                print(f"      ✓ {item}")
            print("    Out of scope:")
            for item in self.q1.out_of_scope:
                print(f"      ✗ {item}")
        else:
            print("    ⚠ NOT ANSWERED")

        print("\n  Q2 — BLAST RADIUS")
        if self.q2:
            print(f"    Level      : {self.q2.level.upper()}")
            print(f"    Description: {self.q2.description}")
            print(f"    Mitigation : {self.q2.mitigation}")
        else:
            print("    ⚠ NOT ANSWERED")

        print("\n  Q3 — SUCCESS DEFINITION")
        if self.q3:
            print(f"    {self.q3.description}")
            for m in self.q3.metrics:
                print(f"      📏 {m}")
        else:
            print("    ⚠ NOT ANSWERED")

        print("\n  Q4 — IRREVERSIBLE ACTIONS + APPROVAL")
        if self.q4:
            print("    Irreversible (require HITL gate):")
            for a in self.q4.irreversible:
                approval = self.q4.approval_map.get(a, "explicit confirmation")
                print(f"      🔒 {a}  →  requires: {approval}")
            print("    Reversible (optional review):")
            for a in self.q4.reversible:
                print(f"      🔓 {a}")
        else:
            print("    ⚠ NOT ANSWERED")

        print("\n  Q5 — ORCHESTRATION PATTERN")
        if self.q5:
            print(f"    Pattern   : {self.q5.pattern}")
            print(f"    Reasoning : {self.q5.reasoning}")
        else:
            print("    ⚠ NOT ANSWERED")

        print(f"\n  → Suggested autonomy level: {self.suggested_autonomy_level()}")

        if not ok:
            print("\n  ⚠ INCOMPLETE — missing answers:")
            for m in missing:
                print(f"    • {m}")
        else:
            print("\n  ✓ All five questions answered — ready to build.")

        hitl_gates = self.suggested_hitl_gates()
        if hitl_gates:
            print(f"\n  Derived HITL gates ({len(hitl_gates)}):")
            for g in hitl_gates:
                icon = "🔒" if not g["reversible"] else "🔍"
                print(f"    {icon} {g['action']}  [{g['gate_type']}]  →  {g['required_approval']}")

        print("\n" + "═" * 65 + "\n")


# ── Preset: PM Research Agent Design ─────────────────────────────────────────

def build_pm_research_agent_design() -> DesignFramework:
    """
    The design answers from PM Research Agent Section.
    """
    return (
        DesignFramework()
        .answer_q1(
            in_scope=[
                "Research competitor positioning, features, pricing, and recent news",
                "Produce structured competitive landscape brief",
                "Search web, Slack, Notion, and Jira for research data",
            ],
            out_of_scope=[
                "Access customer data",
                "Access financial projections",
                "Access HR systems",
                "Send or post anything without PM approval",
            ],
        )
        .answer_q2(
            description=(
                "Wrong research finding goes to CPO in a brief → "
                "embarrassment, potential strategic misstep"
            ),
            level="high",
            mitigation="All briefs require PM review before distribution. No external posting autonomy.",
        )
        .answer_q3(
            description=(
                "Brief covers 4 competitors with feature comparison table, pricing summary, "
                "3 recent announcements per competitor, and competitive gaps section."
            ),
            metrics=[
                "PM review time under 20 minutes (editing not rewriting)",
                "PM satisfaction score ≥ 4/5 across first 10 runs",
                "Zero instances of unsourced factual claims",
            ],
        )
        .answer_q4(
            irreversible=[
                "Post to Slack",
                "Create Jira ticket",
            ],
            reversible=[
                "Create Notion page (draft — can be deleted)",
                "Read from Slack",
                "Read from Notion",
                "Web search",
                "Jira search",
            ],
            approval_map={
                "Post to Slack": "PM must explicitly say 'post it'",
                "Create Jira ticket": "PM approval required",
                "Create Notion page (draft — can be deleted)": "PM must approve draft brief first",
            },
        )
        .answer_q5(
            pattern="sequential+parallel",
            reasoning=(
                "Sequential outer loop: scope → research → analyse → draft → review → publish. "
                "Parallel inner loop inside 'research': search web, Slack, Notion simultaneously per competitor. "
                "Most common enterprise pattern — sequential backbone, parallel where independent."
            ),
        )
    )
