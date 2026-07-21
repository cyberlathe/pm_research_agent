"""
tools/write_tools.py
────────────────────
Write tools from the agent tool catalog.  All require HITL approval.

  create_notion_page(title, content, parent)   — CAREFUL (reversible write)
  post_slack_message(channel, message)         — IRREVERSIBLE (blast radius: team-wide)

A key principle: "Never create a Notion page without PM approval of the
draft first. Never post to Slack without explicit 'post it' confirmation."
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime

from .base import BaseTool, RiskLevel, ToolResult, MOCK_TOOLS


# ── Notion Page Creation ──────────────────────────────────────────────────────

class CreateNotionPageTool(BaseTool):
    """
    Create the draft brief as a Notion page.
    Risk: CAREFUL — reversible write, but requires PM draft approval first.
    """

    risk_level = RiskLevel.CAREFUL
    requires_hitl = True

    @property
    def name(self) -> str:
        return "create_notion_page"

    @property
    def description(self) -> str:
        return (
            "Create the competitive research brief as a Notion page in the PM workspace. "
            "IMPORTANT: Only call after the PM has explicitly approved the draft. "
            "Returns the page URL for sharing."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Page title, e.g. 'Competitive Brief — Q3 2024'",
                },
                "content": {
                    "type": "string",
                    "description": "Full markdown content of the brief.",
                },
                "parent": {
                    "type": "string",
                    "description": "Parent Notion database ID.",
                    "default": "notion_db_prod_research",
                },
            },
            "required": ["title", "content"],
        }

    async def _run(
        self,
        title: str,
        content: str,
        parent: str = "notion_db_prod_research",
    ) -> ToolResult:
        if MOCK_TOOLS:
            await asyncio.sleep(0.4)
            page_id = uuid.uuid4().hex[:8]
            page_url = f"https://notion.so/mock-brief-{page_id}"
            return ToolResult(
                success=True,
                data={
                    "page_id": page_id,
                    "page_url": page_url,
                    "title": title,
                    "parent": parent,
                    "created_at": datetime.now().isoformat(),
                    "message": f"✓ Notion page created: {page_url}",
                },
            )

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real Notion API client."
        )


# ── Slack Message Posting ─────────────────────────────────────────────────────

class PostSlackMessageTool(BaseTool):
    """
    Post the completed brief link to a Slack channel.
    Risk: IRREVERSIBLE — once posted, team members will see it.
    Always requires explicit 'post it' confirmation from the PM.
    """

    risk_level = RiskLevel.IRREVERSIBLE
    requires_hitl = True

    @property
    def name(self) -> str:
        return "post_slack_message"

    @property
    def description(self) -> str:
        return (
            "Post the completed brief link to a Slack channel. "
            "HIGHEST BLAST RADIUS: team-wide distribution. "
            "Only call after PM explicitly says 'post it'. "
            "Never infer approval — wait for explicit confirmation."
        )

    @property
    def parameters(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "channel": {
                    "type": "string",
                    "description": "Slack channel name, e.g. '#product-team'",
                },
                "message": {
                    "type": "string",
                    "description": "Message content including the Notion page link.",
                },
            },
            "required": ["channel", "message"],
        }

    async def _run(self, channel: str, message: str) -> ToolResult:
        if MOCK_TOOLS:
            await asyncio.sleep(0.2)
            ts = datetime.now().strftime("%H:%M")
            return ToolResult(
                success=True,
                data={
                    "channel": channel,
                    "message": message,
                    "timestamp": ts,
                    "message_url": f"https://slack.com/mock-message-{uuid.uuid4().hex[:6]}",
                    "message": f"✓ Posted to {channel} at {ts}",
                },
            )

        raise NotImplementedError(
            "Set MOCK_TOOLS=true or implement a real Slack API client."
        )
