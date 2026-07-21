#!/usr/bin/env python3
"""
examples/run_design_framework.py
──────────────────────────────────
Five Design Questions demo.

Shows two things:
  1. The pre-built PM Research Agent design Brief from the case study)
  2. An interactive questionnaire to design a new agent from scratch
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.design_framework import DesignFramework, build_pm_research_agent_design
from agents.autonomy import print_ladder


def run_preset_demo():
    """Show the pre-built PM Research Agent design."""
    print("\n" + "═" * 65)
    print("  PRESET: PM RESEARCH AGENT DESIGN")
    print("═" * 65)
    df = build_pm_research_agent_design()
    df.print_summary()


def run_interactive():
    """Interactive five-question design framework."""
    print("\n" + "═" * 65)
    print("  INTERACTIVE AGENT DESIGN FRAMEWORK")
    print("═" * 65)
    print("  Answer the 5 pre-build design questions to design your agent.")
    print("  Press Enter to use the default/example answer.\n")

    df = DesignFramework()

    # Q1
    print("─" * 65)
    print("Q1: What exactly should this agent do — and not do?")
    print("(The scope definition. The 'not do' is as important as the 'do'.)")
    scope = input("\n  In scope (comma-separated): ").strip()
    out_of_scope = input("  Out of scope (comma-separated): ").strip()

    df.answer_q1(
        in_scope=[s.strip() for s in scope.split(",") if s.strip()] or ["Task A", "Task B"],
        out_of_scope=[s.strip() for s in out_of_scope.split(",") if s.strip()] or ["HR data", "Financial data"],
    )

    # Q2
    print("\n─" * 65)
    print("Q2: What is the blast radius if this agent makes a mistake?")
    print("  Levels: none / low / medium / high / severe")
    desc = input("\n  Describe the worst-case mistake: ").strip() or "Wrong output visible to stakeholders"
    level = input("  Blast radius level [medium]: ").strip() or "medium"
    mitigation = input("  Mitigation strategy: ").strip() or "Human review before distribution"

    valid_levels = {"none", "low", "medium", "high", "severe"}
    if level not in valid_levels:
        level = "medium"

    df.answer_q2(description=desc, level=level, mitigation=mitigation)

    # Q3
    print("\n─" * 65)
    print("Q3: What does success look like — precisely enough to measure?")
    desc = input("\n  Success definition: ").strip() or "Output meets quality bar in under 30 minutes"
    metrics_raw = input("  Measurable metrics (comma-separated): ").strip()
    metrics = [m.strip() for m in metrics_raw.split(",") if m.strip()] or ["Review time < 20 min", "Satisfaction ≥ 4/5"]

    df.answer_q3(description=desc, metrics=metrics)

    # Q4
    print("\n─" * 65)
    print("Q4: Which actions are irreversible, and what approval do they need?")
    irreversible_raw = input("\n  Irreversible actions (comma-separated): ").strip()
    reversible_raw = input("  Reversible actions (comma-separated): ").strip()
    irreversible = [a.strip() for a in irreversible_raw.split(",") if a.strip()] or ["Send email", "Post to Slack"]
    reversible = [a.strip() for a in reversible_raw.split(",") if a.strip()] or ["Read data", "Create draft"]

    approval_map = {}
    if irreversible:
        print("\n  For each irreversible action, specify required approval:")
        for action in irreversible:
            approval = input(f"    '{action}' requires: ").strip() or "explicit human confirmation"
            approval_map[action] = approval

    df.answer_q4(irreversible=irreversible, reversible=reversible, approval_map=approval_map)

    # Q5
    print("\n─" * 65)
    print("Q5: What orchestration pattern fits this workflow?")
    print("  Options: sequential / parallel / hierarchical / event-driven / sequential+parallel")
    pattern = input("\n  Pattern [sequential+parallel]: ").strip() or "sequential+parallel"
    reasoning = input("  Reasoning: ").strip() or "Sequential outer loop with parallel research inner loop"

    valid_patterns = {"sequential", "parallel", "hierarchical", "event-driven", "sequential+parallel"}
    if pattern not in valid_patterns:
        pattern = "sequential"

    df.answer_q5(pattern=pattern, reasoning=reasoning)

    # Summary
    df.print_summary()


def main():
    print_ladder()

    print("\nChoose demo:")
    print("  1. Show pre-built PM Research Agent design")
    print("  2. Interactive 5-question framework for a new agent")
    choice = input("\nChoice [1]: ").strip() or "1"

    if choice == "2":
        run_interactive()
    else:
        run_preset_demo()


if __name__ == "__main__":
    main()
