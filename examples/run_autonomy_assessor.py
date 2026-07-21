#!/usr/bin/env python3
"""
examples/run_autonomy_assessor.py
───────────────────────────────────
Autonomy Ladder assessor demo.

Shows the full 5-level ladder and runs assessments for:
  1. PM Research Agent (
  2. A high-blast-radius agent (e.g. email blast sender)
  3. A low-risk agent (e.g. FAQ bot)
  4. Interactive assessment for any custom use case
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.autonomy import (
    BlastRadius, assess_autonomy_level, print_ladder, print_assessment
)


def run_preset_assessments():
    cases = [
        {
            "name": "PM Research Agent (case study)",
            "blast_radius": BlastRadius.HIGH,
            "is_reversible": False,     # Slack posts can't be un-posted
            "is_measurable": True,      # PM satisfaction score, review time
            "has_external_writes": True,
            "has_multiple_tools": True,
        },
        {
            "name": "Email Blast Sender",
            "blast_radius": BlastRadius.SEVERE,
            "is_reversible": False,
            "is_measurable": True,
            "has_external_writes": True,
            "has_multiple_tools": False,
        },
        {
            "name": "Internal FAQ Bot",
            "blast_radius": BlastRadius.LOW,
            "is_reversible": True,
            "is_measurable": True,
            "has_external_writes": False,
            "has_multiple_tools": False,
        },
        {
            "name": "Ticket Triage Agent",
            "blast_radius": BlastRadius.MEDIUM,
            "is_reversible": True,      # Re-labelling tickets is reversible
            "is_measurable": True,
            "has_external_writes": True,
            "has_multiple_tools": True,
        },
    ]

    print_ladder()

    for case in cases:
        name = case.pop("name")
        print(f"\n  Assessing: {name}")
        result = assess_autonomy_level(**case)
        print_assessment(result)


def run_interactive():
    print("\n" + "═" * 65)
    print("  INTERACTIVE AUTONOMY ASSESSOR")
    print("═" * 65)

    br_map = {"none": BlastRadius.NONE, "low": BlastRadius.LOW,
              "medium": BlastRadius.MEDIUM, "high": BlastRadius.HIGH, "severe": BlastRadius.SEVERE}

    br_input = input("\nBlast radius [none/low/medium/high/severe]: ").strip().lower() or "medium"
    blast = br_map.get(br_input, BlastRadius.MEDIUM)

    reversible = input("Are all actions reversible? [y/n]: ").strip().lower() != "n"
    measurable = input("Is success measurable? [y/n]: ").strip().lower() != "n"
    writes = input("Does the agent write to external systems? [y/n]: ").strip().lower() == "y"
    multi_tools = input("Does the agent use 3+ tools? [y/n]: ").strip().lower() == "y"

    result = assess_autonomy_level(
        blast_radius=blast,
        is_reversible=reversible,
        is_measurable=measurable,
        has_external_writes=writes,
        has_multiple_tools=multi_tools,
    )
    print_assessment(result)


def main():
    print("\nChoose demo:")
    print("  1. Pre-built assessments (4 agent types)")
    print("  2. Interactive assessment")
    choice = input("\nChoice [1]: ").strip() or "1"

    if choice == "2":
        print_ladder()
        run_interactive()
    else:
        run_preset_assessments()


if __name__ == "__main__":
    main()
