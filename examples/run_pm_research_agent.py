#!/usr/bin/env python3
"""
examples/run_pm_research_agent.py
───────────────────────────────────
Full end-to-end demo of the PM Research Agent.

Runs all 6 phases:
  1. Scope clarification
  2. Parallel research (web + Slack + Notion + Jira)
  3. Synthesis + gap analysis
  4. Draft review checkpoint (HITL gate)
  5. Notion page creation
  6. Slack distribution (explicit confirmation required)

Set MOCK_TOOLS=true (default) to run without real API credentials.
Set HITL_MODE=auto_approve to skip interactive prompts (for CI/testing).
"""

import asyncio
import os
import sys

# Allow running from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from agents.pm_research_agent import PMResearchAgent
from config.llm_client import get_provider_name, get_model_name


async def main():
    print("\n" + "═" * 65)
    print("  PM RESEARCH AGENT — Demo")
    print(f"  Provider: {get_provider_name().upper()}  |  Model: {get_model_name()}")
    print(f"  Mock tools: {os.getenv('MOCK_TOOLS', 'true')}  |  HITL mode: {os.getenv('HITL_MODE', 'interactive')}")
    print("═" * 65)

    # This is Senior Product Managers brief
    user_request = (f"I want an agent that can produce a competitive landscape brief in" 
                    " under thirty minutes, at a quality level where my team needs to edit"
                    " — not rewrite — the output, and where I can hand it to the CPO with confidence")

    agent = PMResearchAgent(verbose=True)
    result = await agent.run(
        user_request=user_request,
        channel="#product-team",
    )

    print("\n" + "═" * 65)
    print("  FINAL RESULT")
    print("═" * 65)
    print(f"  Success         : {result.success}")
    print(f"  Competitors     : {', '.join(result.competitors)}")
    print(f"  Phases completed: {len(result.phases_completed)}")
    for p in result.phases_completed:
        print(f"    ✓ {p}")

    if result.draft_brief:
        print(f"\n  Brief length    : {len(result.draft_brief)} chars")
        print(f"  Brief preview   :")
        print("  " + result.draft_brief[:300].replace("\n", "\n  "))

    if result.notion_page_url:
        print(f"\n  Notion URL      : {result.notion_page_url}")

    if result.slack_posted:
        print(f"  Slack           : ✓ Posted to #product-team")

    if result.aborted_at:
        print(f"\n  ✗ Aborted at: {result.aborted_at}")

    print("═" * 65 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
