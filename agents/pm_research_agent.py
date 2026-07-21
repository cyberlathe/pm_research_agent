"""
agents/pm_research_agent.py
────────────────────────────
The PM Research Agent (complete implementation)

Six phases mapped directly from the workflow design board:

  Phase 1: Scope clarification         (read-only, no approval)
  Phase 2: Parallel research            (read-only, no approval, parallel pattern)
  Phase 3: Synthesis + gap analysis     (in-context only, no approval)
  Phase 4: Draft review checkpoint  ⚑  (HITL gate 1 — PM reviews draft)
  Phase 5: Notion page creation     ⚑  (write action, PM approved draft)
  Phase 6: Slack distribution        ⚑  (irreversible, explicit 'post it' required)

The agent uses the system prompt built in agents/system_prompt.py,
the tool catalog from tools/, the parallel orchestrator for Phase 2,
and the HITL module for gates at Phases 4 and 6.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List

from config.llm_client import chat, get_provider_name, get_model_name
from tools import (
    SearchWebTool, SearchSlackTool, SearchNotionTool, SearchJiraTool,
    CreateNotionPageTool, PostSlackMessageTool,
)
from orchestration.parallel import ParallelOrchestrator, ParallelTask, TaskResult
from hitl.triggers import (
    output_review, pre_action_approval, scope_escalation, HITLTriggerType
)
from agents.system_prompt import build_pm_research_agent_prompt


# ── Tool instances ────────────────────────────────────────────────────────────

_search_web    = SearchWebTool()
_search_slack  = SearchSlackTool()
_search_notion = SearchNotionTool()
_search_jira   = SearchJiraTool()
_create_notion = CreateNotionPageTool()
_post_slack    = PostSlackMessageTool()

ALL_TOOLS = [
    _search_web, _search_slack, _search_notion, _search_jira,
    _create_notion, _post_slack,
]


# ── Result types ──────────────────────────────────────────────────────────────

@dataclass
class CompetitorResearch:
    competitor: str
    web_results: list[dict] = field(default_factory=list)
    slack_mentions: list[dict] = field(default_factory=list)
    notion_pages: list[dict] = field(default_factory=list)
    jira_tickets: list[dict] = field(default_factory=list)


@dataclass
class PMResearchAgentResult:
    competitors: list[str] = field(default_factory=list)
    research: list[CompetitorResearch] = field(default_factory=list)
    draft_brief: str = ""
    notion_page_url: str | None = None
    slack_posted: bool = False
    phases_completed: list[str] = field(default_factory=list)
    aborted_at: str | None = None

    @property
    def success(self) -> bool:
        return self.aborted_at is None and bool(self.draft_brief)


# ── The Agent ─────────────────────────────────────────────────────────────────

class PMResearchAgent:
    """
    Full implementation of the PM Research Agent.

    Design decisions encoded:
    - Autonomy Level 4 (autonomous agent with HITL checkpoints)
    - Sequential outer loop: Phase 1 → 2 → 3 → 4 → 5 → 6
    - Parallel inner loop in Phase 2: research all competitors simultaneously
    - HITL gates at Phase 4 (draft review) and Phase 6 (Slack post)
    - Forbidden: HR/Finance/Legal access, posting without explicit approval
    - Escalation conditions encoded in system prompt
    """

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.system_prompt = build_pm_research_agent_prompt()
        self._tool_defs = [t.to_llm_definition() for t in ALL_TOOLS]

    # ── Public entry point ────────────────────────────────────────────────────

    async def run(
        self,
        user_request: str,
        channel: str = "#product-team",
    ) -> PMResearchAgentResult:
        """
        Run the full 6-phase PM Research Agent workflow.

        Parameters
        ----------
        user_request : Natural language request from the PM,
                       e.g. "Research our top 3 competitors: Salesforce, HubSpot, Pipedrive"
        channel      : Slack channel for optional final distribution.
        """
        result = PMResearchAgentResult()
        self._log(f"\n{'═'*65}")
        self._log(f"  PM RESEARCH AGENT  [{get_provider_name().upper()} / {get_model_name()}]")
        self._log(f"{'═'*65}")
        # self._log(f"  Request: {user_request}")

        # ── Phase 1: Scope Clarification ──────────────────────────────────────
        self._log_phase(1, "Scope Clarification")
        competitors = await self._phase1_clarify_scope(user_request)
        if not competitors:
            result.aborted_at = "Phase 1: no competitors identified"
            return result
        result.competitors = competitors
        result.phases_completed.append("Phase 1: Scope Clarification")
        self._log(f"  → Researching: {', '.join(competitors)}")

        # ── Phase 2: Parallel Research ────────────────────────────────────────
        self._log_phase(2, "Parallel Research")
        research_data = await self._phase2_parallel_research(competitors)
        result.research = research_data
        result.phases_completed.append("Phase 2: Parallel Research")

        # ── Phase 3: Synthesis + Gap Analysis ────────────────────────────────
        self._log_phase(3, "Synthesis + Gap Analysis")
        synthesis = await self._phase3_synthesise(research_data, user_request)
        result.phases_completed.append("Phase 3: Synthesis")

        # ── Phase 4: Draft + HITL Review Gate ────────────────────────────────
        self._log_phase(4, "Draft Brief + PM Review ⚑")
        draft = await self._phase4_draft_and_review(synthesis, competitors)
        if draft is None:
            result.aborted_at = "Phase 4: PM rejected draft"
            result.phases_completed.append("Phase 4: Draft Rejected")
            self._log("  ✗ PM rejected the draft. Stopping.")
            return result
        result.draft_brief = draft
        result.phases_completed.append("Phase 4: Draft Approved")

        # ── Phase 5: Notion Page Creation ────────────────────────────────────
        self._log_phase(5, "Notion Page Creation ⚑")
        notion_url = await self._phase5_create_notion_page(draft, competitors)
        if notion_url:
            result.notion_page_url = notion_url
            result.phases_completed.append("Phase 5: Notion Page Created")

        # ── Phase 6: Slack Distribution ───────────────────────────────────────
        self._log_phase(6, "Slack Distribution ⚑")
        posted = await self._phase6_slack_distribution(notion_url, competitors, channel)
        result.slack_posted = posted
        result.phases_completed.append(f"Phase 6: Slack {'Posted' if posted else 'Skipped'}")

        # ── Final summary ──────────────────────────────────────────────────────
        self._log(f"\n{'─'*65}")
        self._log(f"  ✓ Agent completed {len(result.phases_completed)} phases")
        for phase in result.phases_completed:
            self._log(f"    • {phase}")

        return result

    # ── Phase 1: Scope Clarification ──────────────────────────────────────────

    async def _phase1_clarify_scope(self, user_request: str) -> list[str]:
        """
        Confirm which competitors to research.
        Retry until a valid competitor list is extracted or the max attempts is reached.
        """        
        max_attempts = 3

        AGENT_RESPONSE_SCHEMA: dict[str, Any] = {
            "type": "json_schema",
            "json_schema": {
                "name": "pm_research_agent_phase1_response",
                "strict": False,
                "schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["question", "competitors"],
                    "properties": {
                        "question": {
                            "type": "string",
                        },
                        "competitors": {
                            "type": "array",
                            "items": {
                                "type": "string",
                                "additionalProperties": False,
                            }
                        }
                    },
                },
            },
        }


        messages = [{
            "role": "user",
            "content": (
                f"{user_request}"
                f"Extract the list of competitor names from this request. "
                f"Return ONLY a JSON object with `question` and `competitors`, for example:\n"
                f"if no competitors are specified, ask a short clarifying question, return an empty `competitors` array:\n"
                f"{{\"question\": \"Which competitors should I research?\", \"competitors\": []}}. "
                f"if competitors are specified, return them in the `competitors` array:\n"
                f"{{\"question\": "", \"competitors\": [\"Salesforce\", \"HubSpot\"]}}. "
                f"Do not include any other text or explanation — only return the JSON object."
                f"Identify the competitors based on users response"
            ),
        }]

        for attempt in range(1, max_attempts + 1):
            response = await chat(
                messages=messages,
                system=self.system_prompt,
                temperature=0.0,
                response_schema=AGENT_RESPONSE_SCHEMA
            )

            response_text = json.loads(response.content) if response.content else {}
            question = response_text.get("question", "")
            competitors = response_text.get("competitors", [])
            if len(competitors) > 0:
                return competitors
            else:
                self._log(
                    f"  ⚠️ Phase 1 attempt {attempt}: model asked for clarification."
                )
                # take input from user if model asks for clarification
                user_input = input(question + ": ")
                messages.append({"role": "assistant", "content": question})
                messages.append({"role": "user", "content": user_input})

                if attempt == max_attempts:
                    break
                continue

        self._log("  ✗ Phase 1 could not determine competitors after multiple attempts.")
        return []

    # ── Phase 2: Parallel Research ────────────────────────────────────────────

    async def _phase2_parallel_research(
        self, competitors: list[str]
    ) -> list[CompetitorResearch]:
        """
        For each competitor, run all four searches in parallel.
        This is the parallel inner loop inside the sequential outer loop.
        """

        async def research_one_competitor(competitor: str) -> CompetitorResearch:
            """Run all four tools in parallel for a single competitor."""
            research = CompetitorResearch(competitor=competitor)

            tasks = [
                ParallelTask(
                    name=f"web:{competitor}",
                    fn=_search_web.run,
                    kwargs={"query": f"{competitor} pricing features announcement", "date_range": "90d"},
                ),
                ParallelTask(
                    name=f"slack:{competitor}",
                    fn=_search_slack.run,
                    kwargs={"query": competitor, "channels": ["#product-team", "#sales"]},
                ),
                ParallelTask(
                    name=f"notion:{competitor}",
                    fn=_search_notion.run,
                    kwargs={"query": competitor},
                ),
                ParallelTask(
                    name=f"jira:{competitor}",
                    fn=_search_jira.run,
                    kwargs={"project": "PRODUCT", "filters": {"label": competitor}},
                ),
            ]

            def merge(results: list[TaskResult]) -> dict:
                return {r.task_name: r.output for r in results if r.success}

            orchestrator = ParallelOrchestrator(
                tasks=tasks,
                merge_fn=merge,
                verbose=self.verbose,
            )
            parallel_result = await orchestrator.run()
            merged = parallel_result.merged_output

            # Unpack merged results
            for task_name, tool_result in merged.items():
                if "web:" in task_name and tool_result:
                    research.web_results = tool_result.data.get("results", [])
                elif "slack:" in task_name and tool_result:
                    research.slack_mentions = tool_result.data.get("messages", [])
                elif "notion:" in task_name and tool_result:
                    research.notion_pages = tool_result.data.get("pages", [])
                elif "jira:" in task_name and tool_result:
                    research.jira_tickets = tool_result.data.get("tickets", [])

            return research

        # Research all competitors — also in parallel (competitor-level parallelism)
        self._log(f"  Researching {len(competitors)} competitors in parallel...")
        tasks = [
            ParallelTask(
                name=competitor,
                fn=research_one_competitor,
                args=(competitor,),
            )
            for competitor in competitors
        ]

        def merge_competitors(results: list[TaskResult]) -> list[CompetitorResearch]:
            return [r.output for r in results if r.success and r.output]

        orchestrator = ParallelOrchestrator(
            tasks=tasks,
            merge_fn=merge_competitors,
            verbose=False,  # inner parallelism already verbose
        )
        result = await orchestrator.run()
        if len(result.merged_output) == 1:
            self._log(
                f"  ✓ Researched {len(result.merged_output)} competitors in "
                f"{result.total_duration_s:.2f}s)"
            )
        else:
            self._log(
                f"  ✓ Researched {len(result.merged_output)} competitors in "
                f"{result.total_duration_s:.2f}s (sequential would have taken "
                f"~{result.sequential_equivalent_s:.2f}s)"
            )
        
        return result.merged_output

    # ── Phase 3: Synthesis ────────────────────────────────────────────────────

    async def _phase3_synthesise(
        self,
        research_data: list[CompetitorResearch],
        original_request: str,
    ) -> str:
        """
        Ask the LLM to synthesise all research into structured findings.
        No external actions — in-context only.
        """
        research_json = json.dumps(
            [
                {
                    "competitor": r.competitor,
                    "web_results": r.web_results[:3],
                    "slack_mentions": r.slack_mentions[:3],
                    "notion_pages": r.notion_pages[:2],
                    "jira_tickets": r.jira_tickets[:3],
                }
                for r in research_data
            ],
            indent=2,
        )

        response = await chat(
            messages=[{
                "role": "user",
                "content": (
                    f"Original research request: {original_request}\n\n"
                    f"Research data collected:\n{research_json}\n\n"
                    "Produce a polished, enterprise-grade competitive landscape synthesis in a professional tone. "
                    "For each competitor, identify:\n"
                    "1. Their positioning and key differentiators\n"
                    "2. Features they have that we may not\n"
                    "3. Pricing structure\n"
                    "4. Recent announcements (last 90 days)\n"
                    "5. Any conflicting data points (flag explicitly)\n\n"
                    "Then identify the top competitive gaps across all competitors, and include a concise executive summary suitable for a PM decision memo."
                ),
            }],
            system=self.system_prompt,
            max_tokens=3000,
        )

        self._log(f"\n{'─'*65}")
        self._log("  Synthesis:")
        self._log(f"{'─'*65}")
        self._log(response.content + ("..." if len(response.content) > 500 else ""))
        self._log(f"{'─'*65}\n")

        return response.content

    # ── Phase 4: Draft + HITL Review Gate ────────────────────────────────────

    async def _phase4_draft_and_review(
        self,
        synthesis: str,
        competitors: list[str],
    ) -> str | None:
        """
        Generate the structured brief, then pause for PM review.
        HITL Gate 1: agent waits here — does not create pages or post anything.
        Returns None if PM rejects.
        """

        # Generate the draft
        response = await chat(
            messages=[{
                "role": "user",
                "content": (
                    f"Based on this synthesis, return a JSON object with two fields: `html` and `notes`. "
                    f"`html` should contain the complete executive competitive brief in HTML format, and `notes` "
                    f"should contain any additional comments or questions in plain text. "
                    f"Return only valid JSON and do not include any other text.\n\n{synthesis}"
                ),
            }],
            system=self.system_prompt,
            max_tokens=4000,
        )

        json_text = self._extract_json_block(response.content)
        if not json_text:
            raise ValueError(
                "Phase 4 response did not contain valid JSON. "
                f"Raw response: {response.content[:300]}"
            )

        parsed = json.loads(json_text)
        html_response = parsed.get("html", "")
        text_response = parsed.get("notes", "")

        draft = html_response
        html_filename = f"{competitors[0].replace(' ', '_')}_executive_brief.html"
        if len(competitors) > 1:
            html_filename = f"competitors_executive_brief.html"
        html_path = Path(html_filename)
        html_path.write_text(html_response, encoding="utf-8")

        self._log(f"\n{'─'*65}")
        self._log("  DRAFT BRIEF PREVIEW (first 500 chars):")
        self._log(f"{'─'*65}\n")
        self._log(f"  ✓ Complete Executive briefing saved as HTML: {html_path}")
        self._log(f"{'─'*65}")
        self._log(text_response[:500] + ("..." if len(text_response) > 500 else ""))

        # HITL Gate: PM review
        approved, note = await output_review(
            output_summary=(
                f"Competitive brief covering: {', '.join(competitors)}. "
                f"~{len(draft)} characters."
            ),
            full_output=draft,
        )

        if not approved:
            return None

        # If PM requested edits
        if note and note.lower() not in ("", "approved", "looks good", "ok"):
            self._log(f"  PM requested edits: {note}")
            revised = await chat(
                messages=[
                    {"role": "user", "content": f"Here is my draft:\n\n{draft}"},
                    {"role": "assistant", "content": "I've reviewed the draft."},
                    {"role": "user", "content": f"Please revise: {note}"},
                ],
                system=self.system_prompt,
                max_tokens=4000,
            )
            draft = revised.content
            self._log("  ✓ Draft revised per PM feedback")

        return draft

    def _extract_json_block(self, text: str) -> str | None:
        if not text:
            return None
        match = re.search(r"```json\s*(\{[\s\S]*\})\s*```", text, flags=re.S)
        if match:
            return match.group(1).strip()
        match = re.search(r"(\{[\s\S]*\})", text, flags=re.S)
        return match.group(1).strip() if match else None

    # ── Phase 5: Notion Page Creation ─────────────────────────────────────────

    async def _phase5_create_notion_page(
        self, draft: str, competitors: list[str]
    ) -> str | None:
        """
        Create the Notion page after PM approval.
        Requires HITL gate (built into CreateNotionPageTool).
        """
        title = f"Competitive Brief — {', '.join(competitors[:2])}" + (
            f" + {len(competitors) - 2} more" if len(competitors) > 2 else ""
        )

        approved, _ = await pre_action_approval(
            action_name="Create Notion page",
            action_details=(
                f"Create a Notion page titled '{title}' in the Product Research database. "
                "This is a reversible write — the page can be deleted if needed."
            ),
            context={"title": title, "database": "notion_db_prod_research"},
        )

        if not approved:
            self._log("  Notion page creation skipped.")
            return None

        result = await _create_notion.run(
            hitl_callback=None,  # already got approval above
            title=title,
            content=draft,
        )

        if result.success:
            url = result.data.get("page_url", "")
            self._log(f"  ✓ Notion page created: {url}")
            return url
        else:
            self._log(f"  ✗ Notion page creation failed: {result.error}")
            return None

    # ── Phase 6: Slack Distribution ───────────────────────────────────────────

    async def _phase6_slack_distribution(
        self,
        notion_url: str | None,
        competitors: list[str],
        channel: str,
    ) -> bool:
        """
        Post the brief link to Slack.
        HIGHEST BLAST RADIUS: requires explicit 'post it' confirmation.
        Never infer approval — wait for explicit PM confirmation.
        """
        if not notion_url:
            self._log("  No Notion URL available. Skipping Slack distribution.")
            return False

        message = (
            f"📊 *Competitive Research Brief* — {', '.join(competitors)}\n"
            f"Reviewed and approved by PM. Full brief: {notion_url}\n"
            f"_Generated by PM Research Agent_"
        )

        approved, note = await pre_action_approval(
            action_name=f"Post to {channel}",
            action_details=(
                f"This will post the brief link to {channel} — visible to all channel members. "
                "This is IRREVERSIBLE (team will see the notification). "
                "Only approve if you have explicitly said 'post it'."
            ),
            context={
                "channel": channel,
                "message_preview": message[:200],
                "notion_url": notion_url,
            },
        )

        if not approved:
            self._log(f"  Slack post to {channel} not approved. Brief stays in Notion only.")
            return False

        result = await _post_slack.run(
            hitl_callback=None,
            channel=channel,
            message=message,
        )

        if result.success:
            self._log(f"  ✓ Posted to {channel}")
            return True
        else:
            self._log(f"  ✗ Slack post failed: {result.error}")
            return False

    # ── Logging ───────────────────────────────────────────────────────────────

    def _log(self, msg: str) -> None:
        if self.verbose:
            print(msg)

    def _log_phase(self, num: int, name: str) -> None:
        if self.verbose:
            print(f"\n{'─'*65}")
            print(f"  Phase {num}: {name}")
            print(f"{'─'*65}")
