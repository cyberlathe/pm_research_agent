"""
tools/search_tools.py
──────────────────────
Read-only research tools from the agent tool catalog:

  search_web(query, date_range)       — web search, no approval
  search_slack(query, channels)       — internal Slack search, no approval
  search_notion(query, database_id)   — Notion workspace search, no approval
  search_jira(project, filters)       — Jira feature-request search, no approval

All four are RiskLevel.SAFE — they are read-only with zero blast radius.
In MOCK_TOOLS mode they return realistic simulated data so the full workflow
can be exercised without live credentials.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from datetime import datetime, timedelta
from typing import Any

from config.llm_client import chat
from .base import BaseTool, RiskLevel, ToolResult, MOCK_TOOLS


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fake_date(days_ago_max: int = 85) -> str:
    delta = timedelta(days=random.randint(1, days_ago_max))
    return (datetime.now() - delta).strftime("%Y-%m-%d")


def _extract_json_block(text: str) -> str | None:
    if not text:
        return None
    match = re.search(r"```json\s*(\{[\s\S]*\})\s*```", text, flags=re.S)
    if match:
        return match.group(1).strip()
    match = re.search(r"(\{[\s\S]*\})", text, flags=re.S)
    return match.group(1).strip() if match else None


async def _generate_synthetic_json(prompt: str) -> tuple[dict[str, Any] | None, str | None]:
    response = await chat(
        messages=[{"role": "user", "content": prompt}],
        system="You are an expert simulation assistant for enterprise product research.",
        max_tokens=900,
        temperature=0.0,
    )
    content = response.content.strip()
    json_text = _extract_json_block(content)
    if not json_text:
        return None, content

    try:
        parsed = json.loads(json_text)
    except json.JSONDecodeError:
        return None, content

    return parsed, None


# ── Web Search ────────────────────────────────────────────────────────────────

class SearchWebTool(BaseTool):
    """Search the web for competitor news, pricing pages, feature announcements."""

    risk_level = RiskLevel.SAFE
    requires_hitl = False

    @property
    def name(self) -> str:
        return "search_web"

    @property
    def description(self) -> str:
        return (
            "Search the web for competitor news, pricing pages, blog posts, and "
            "press releases. Primary external research source. Specify a date_range "
            "like '90d' to restrict to recent results."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query, e.g. 'Competitor X pricing 2024'",
                },
                "date_range": {
                    "type": "string",
                    "description": "Optional. Restrict results e.g. '90d', '30d', '1y'",
                    "default": "90d",
                },
            },
            "required": ["query"],
        }

    async def _run(self, query: str, date_range: str = "90d") -> ToolResult:
        if MOCK_TOOLS:
            await asyncio.sleep(0.3)
            prompt = (
                "You are an expert web research assistant. Given a search query and a date range, "
                "return a single JSON object only with the schema:\n"
                "{\n"
                "  \"query\": \"string\",\n"
                "  \"date_range\": \"string\",\n"
                "  \"results\": [\n"
                "    {\n"
                "      \"title\": \"string\",\n"
                "      \"url\": \"string\",\n"
                "      \"date\": \"YYYY-MM-DD\",\n"
                "      \"snippet\": \"string\"\n"
                "    }\n"
                "  ]\n"
                "}\n\n"
                "Use the exact query and date_range values provided. Provide up to five realistic, enterprise-focused web research entries. "
                "Do not include markdown, explanation, or any extra text outside the JSON."
            )
            prompt += f"\n\nQuery: \"{query}\"\nDate range: \"{date_range}\""
            parsed, raw = await _generate_synthetic_json(prompt)
            if parsed is None:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Web mock generation failed. Raw response: {raw[:300]}",
                )
            if not self._validate_response(parsed):
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"LLM response did not match expected web search schema. Parsed JSON: {parsed}"
                )
            return ToolResult(success=True, data=parsed)

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real web search API client."
        )

    def _extract_json_block(self, text: str) -> str | None:
        if not text:
            return None
        match = re.search(r"```json\s*(\{.*\})\s*```", text, flags=re.S)
        if match:
            return match.group(1).strip()
        match = re.search(r"(\{.*\})", text, flags=re.S)
        return match.group(1).strip() if match else None

    def _validate_response(self, payload: dict[str, Any]) -> bool:
        if not isinstance(payload, dict):
            return False
        if not isinstance(payload.get("query"), str):
            return False
        if not isinstance(payload.get("date_range"), str):
            return False
        results = payload.get("results")
        if not isinstance(results, list):
            return False
        for item in results:
            if not isinstance(item, dict):
                return False
            if not all(
                isinstance(item.get(field), str) for field in ["title", "url", "date", "snippet"]
            ):
                return False
        return True


# ── Slack Search ──────────────────────────────────────────────────────────────

class SearchSlackTool(BaseTool):
    """Search internal Slack channels for competitor mentions and sales notes."""

    risk_level = RiskLevel.SAFE
    requires_hitl = False

    @property
    def name(self) -> str:
        return "search_slack"

    @property
    def description(self) -> str:
        return (
            "Search internal Slack channels for competitor mentions, customer "
            "feedback threads, and sales call notes shared by the team. "
            "Restricted to approved channels."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query, e.g. 'CompetitorX pricing complaint'",
                },
                "channels": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Channel names to search, e.g. ['#product-team', '#sales']",
                    "default": ["#product-team", "#sales"],
                },
            },
            "required": ["query"],
        }

    async def _run(self, query: str, channels: list[str] | None = None) -> ToolResult:
        channels = channels or ["#product-team", "#sales"]
        if MOCK_TOOLS:
            await asyncio.sleep(0.2)
            prompt = (
                "You are a corporate product research assistant. Given a Slack search query and a set "
                "of channel names, produce a strict JSON object only with the schema:\n"
                "{\n"
                "  \"query\": \"string\",\n"
                "  \"channels_searched\": [\"string\"],\n"
                "  \"messages\": [\n"
                "    {\n"
                "      \"channel\": \"string\",\n"
                "      \"author\": \"string\",\n"
                "      \"date\": \"YYYY-MM-DD\",\n"
                "      \"text\": \"string\"\n"
                "    }\n"
                "  ]\n"
                "}\n"
                "Create three realistic internal messages that reflect product, sales, or customer feedback conversations "
                "about the competitor named in the query. Do not include any text outside the JSON object."
            )
            prompt += f"\n\nQuery: \"{query}\"\nChannels: {json.dumps(channels)}"
            parsed, raw = await _generate_synthetic_json(prompt)
            if parsed is None:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Slack mock generation failed. Raw response: {raw[:300]}",
                )
            return ToolResult(success=True, data=parsed)

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real Slack API client."
        )


# ── Notion Search ─────────────────────────────────────────────────────────────

class SearchNotionTool(BaseTool):
    """Search the product team's Notion workspace for past research."""

    risk_level = RiskLevel.SAFE
    requires_hitl = False

    @property
    def name(self) -> str:
        return "search_notion"

    @property
    def description(self) -> str:
        return (
            "Search the product team's Notion workspace for past competitive research, "
            "product specs, and customer interview notes. Restrict to a specific "
            "database by providing database_id."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query",
                },
                "database_id": {
                    "type": "string",
                    "description": "Notion database ID, e.g. 'notion_db_prod_research'",
                    "default": "notion_db_prod_research",
                },
            },
            "required": ["query"],
        }

    async def _run(self, query: str, database_id: str = "notion_db_prod_research") -> ToolResult:
        if MOCK_TOOLS:
            await asyncio.sleep(0.2)
            prompt = (
                "You are a product research assistant generating synthetic Notion research pages. "
                "Given a search query and a Notion database ID, return a strict JSON object only with the schema:\n"
                "{\n"
                "  \"query\": \"string\",\n"
                "  \"database_id\": \"string\",\n"
                "  \"pages\": [\n"
                "    {\n"
                "      \"title\": \"string\",\n"
                "      \"url\": \"string\",\n"
                "      \"last_edited\": \"YYYY-MM-DD\",\n"
                "      \"excerpt\": \"string\"\n"
                "    }\n"
                "  ]\n"
                "}\n"
                "Create two realistic Notion page summaries that reflect previous competitor research, win/loss analysis, or product strategy notes. "
                "Do not include text outside the JSON object."
            )
            prompt += f"\n\nQuery: \"{query}\"\nDatabase ID: \"{database_id}\""
            parsed, raw = await _generate_synthetic_json(prompt)
            if parsed is None:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Notion mock generation failed. Raw response: {raw[:300]}",
                )
            return ToolResult(success=True, data=parsed)

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real Notion API client."
        )


# ── Jira Search ───────────────────────────────────────────────────────────────

class SearchJiraTool(BaseTool):
    """Search for feature requests tagged with competitor names in Jira."""

    risk_level = RiskLevel.SAFE
    requires_hitl = False

    @property
    def name(self) -> str:
        return "search_jira"

    @property
    def description(self) -> str:
        return (
            "Search for feature requests and bug reports tagged with competitor names "
            "in Jira. Reveals what customers want that competitors already have."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "project": {
                    "type": "string",
                    "description": "Jira project key, e.g. 'PRODUCT'",
                    "default": "PRODUCT",
                },
                "filters": {
                    "type": "object",
                    "description": "Additional JQL filters, e.g. {'label': 'CompetitorX', 'type': 'Story'}",
                    "default": {},
                },
            },
            "required": ["project"],
        }

    async def _run(self, project: str = "PRODUCT", filters: dict | None = None) -> ToolResult:
        if MOCK_TOOLS:
            await asyncio.sleep(0.15)
            prompt = (
                "You are a product research assistant generating synthetic Jira tickets. "
                "Given a project key and filter criteria, return a strict JSON object only with the schema:\n"
                "{\n"
                "  \"project\": \"string\",\n"
                "  \"filters\": {\"string\": \"string\"},\n"
                "  \"tickets\": [\n"
                "    {\n"
                "      \"id\": \"string\",\n"
                "      \"type\": \"string\",\n"
                "      \"title\": \"string\",\n"
                "      \"priority\": \"string\",\n"
                "      \"votes\": \"number\",\n"
                "      \"label\": \"string\",\n"
                "      \"created\": \"YYYY-MM-DD\",\n"
                "      \"comment_count\": \"number\"\n"
                "    }\n"
                "  ]\n"
                "}\n"
                "Create three realistic Jira tickets that reflect feature requests or customer issues tied to the provided filters. "
                "Do not include text outside the JSON object."
            )
            prompt += f"\n\nProject: \"{project}\"\nFilters: {json.dumps(filters or {})}"
            parsed, raw = await _generate_synthetic_json(prompt)
            if parsed is None:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Jira mock generation failed. Raw response: {raw[:300]}",
                )
            return ToolResult(success=True, data=parsed)

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real Jira API client."
        )
