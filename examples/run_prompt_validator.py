#!/usr/bin/env python3
"""
examples/run_prompt_validator.py
─────────────────────────────────
Six Prompt Pitfalls validator demo.

Tests three prompts against the six-pitfall checker:
  1. A bad prompt (violates most pitfalls)
  2. A mediocre prompt (partial violations)
  3. The production PM Research Agent prompt (should pass cleanly)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.prompt_validator import validate_prompt, print_report
from agents.system_prompt import build_pm_research_agent_prompt


# ── Test prompts ──────────────────────────────────────────────────────────────

BAD_PROMPT = """
You are a helpful research agent. Research competitors and produce a brief.
Be thorough and accurate. Use the tools available to you.
""".strip()

MEDIOCRE_PROMPT = """
You are a product research agent. Your job is to research competitors.

You have access to web search, Slack, and Notion.

Do the following:
- Search the web for competitor info
- Check Slack for mentions
- Write a brief based on what you find

Don't do anything harmful. Be accurate. Include sources.
""".strip()

PRODUCTION_PROMPT = build_pm_research_agent_prompt()


def main():
    test_cases = [
        ("BAD PROMPT (most pitfalls expected)", BAD_PROMPT),
        ("MEDIOCRE PROMPT (partial violations)", MEDIOCRE_PROMPT),
        ("PRODUCTION PROMPT (production agent)", PRODUCTION_PROMPT),
    ]

    for label, prompt in test_cases:
        print(f"\n{'═'*65}")
        print(f"  Testing: {label}")
        print(f"  (Preview: {prompt[:80].strip()}...)")
        report = validate_prompt(prompt)
        print_report(report)

    # Summary table
    print("\n" + "═" * 65)
    print("  SUMMARY")
    print("═" * 65)
    print(f"  {'Prompt':<40} {'Score':>6}  Grade")
    print("  " + "─" * 55)
    for label, prompt in test_cases:
        report = validate_prompt(prompt)
        print(f"  {label:<40} {report.score:>3}/6   {report.grade}")
    print("═" * 65 + "\n")


if __name__ == "__main__":
    main()
