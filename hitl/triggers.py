"""
hitl/triggers.py  +  hitl/review_queue.py  (combined)
────────────────────────────────────────────────────────
Human-in-the-Loop: When to Pause, Confirm, and Escalate

Four HITL trigger types:
  1. Pre-action approval  — always for irreversible actions
  2. Confidence threshold — when agent signals low certainty
  3. Output review        — staged, removed as trust builds
  4. Scope escalation     — always when task grows unexpectedly

Plus a ReviewQueue that manages pending approvals in memory.
"""

from __future__ import annotations

import asyncio
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

HITL_MODE = os.getenv("HITL_MODE", "interactive").lower()


# ── Trigger Types ─────────────────────────────────────────────────────────────

class HITLTriggerType(str, Enum):
    PRE_ACTION_APPROVAL   = "pre_action_approval"    # Always for irreversible
    CONFIDENCE_THRESHOLD  = "confidence_threshold"   # When agent signals uncertainty
    OUTPUT_REVIEW         = "output_review"          # Staged — remove as trust builds
    SCOPE_ESCALATION      = "scope_escalation"       # When task grows unexpectedly


@dataclass
class HITLRequest:
    """A single request for human review."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    trigger_type: HITLTriggerType = HITLTriggerType.PRE_ACTION_APPROVAL
    title: str = ""
    description: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    options: list[str] = field(default_factory=lambda: ["approve", "reject"])
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    resolved: bool = False
    resolution: str | None = None
    resolution_note: str | None = None

    def is_approved(self) -> bool:
        return self.resolved and self.resolution == "approve"


# ── Review Queue ──────────────────────────────────────────────────────────────

class ReviewQueue:
    """
    In-memory queue for human review requests.
    In production, this would persist to a database and push notifications
    to Slack/email so reviewers don't have to poll.
    """

    def __init__(self):
        self._pending: dict[str, HITLRequest] = {}
        self._resolved: list[HITLRequest] = []

    def submit(self, request: HITLRequest) -> str:
        """Submit a review request. Returns the request ID."""
        self._pending[request.id] = request
        return request.id

    def resolve(self, request_id: str, resolution: str, note: str = "") -> bool:
        """Resolve a pending request. Returns True if found and resolved."""
        if request_id not in self._pending:
            return False
        req = self._pending.pop(request_id)
        req.resolved = True
        req.resolution = resolution
        req.resolution_note = note
        self._resolved.append(req)
        return True

    def get_pending(self) -> list[HITLRequest]:
        return list(self._pending.values())

    def get_resolved(self) -> list[HITLRequest]:
        return self._resolved.copy()

    @property
    def pending_count(self) -> int:
        return len(self._pending)


# ── Global queue instance ─────────────────────────────────────────────────────
_queue = ReviewQueue()


def get_queue() -> ReviewQueue:
    return _queue


# ── Interactive HITL handler ──────────────────────────────────────────────────

async def request_human_approval(
    title: str,
    description: str,
    trigger_type: HITLTriggerType = HITLTriggerType.PRE_ACTION_APPROVAL,
    context: dict | None = None,
    options: list[str] | None = None,
) -> tuple[bool, str]:
    """
    Request human approval for an action.

    Returns (approved: bool, note: str).

    In 'auto_approve' mode (for testing), automatically approves.
    In 'interactive' mode, prompts the user in the terminal.
    """
    options = options or ["approve", "reject"]
    request = HITLRequest(
        trigger_type=trigger_type,
        title=title,
        description=description,
        context=context or {},
        options=options,
    )

    if HITL_MODE == "auto_approve":
        # Test/CI mode — skip human review
        _queue.submit(request)
        _queue.resolve(request.id, "approve", "auto-approved (HITL_MODE=auto_approve)")
        return True, "auto-approved"

    # Interactive terminal mode
    _queue.submit(request)
    _print_hitl_request(request)

    while True:
        try:
            user_input = input(f"  Decision [{'/'.join(options)}] (or type a note): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\n  [Interrupted — defaulting to reject]")
            user_input = "reject"

        # Check for note with decision: "approve: looks good"
        note = ""
        if ":" in user_input:
            parts = user_input.split(":", 1)
            user_input = parts[0].strip()
            note = parts[1].strip()

        # Match to options
        matched = next((o for o in options if o.lower().startswith(user_input)), None)
        if matched:
            _queue.resolve(request.id, matched, note)
            approved = matched == "approve"
            icon = "✓" if approved else "✗"
            print(f"  {icon} {matched.upper()}{': ' + note if note else ''}\n")
            return approved, note
        else:
            print(f"  Please enter one of: {', '.join(options)}")


def _print_hitl_request(req: HITLRequest) -> None:
    """Print a formatted HITL review request to the terminal."""
    trigger_labels = {
        HITLTriggerType.PRE_ACTION_APPROVAL: "⚑ PRE-ACTION APPROVAL",
        HITLTriggerType.CONFIDENCE_THRESHOLD: "⚡ CONFIDENCE THRESHOLD",
        HITLTriggerType.OUTPUT_REVIEW: "👁 OUTPUT REVIEW",
        HITLTriggerType.SCOPE_ESCALATION: "🚨 SCOPE ESCALATION",
    }
    label = trigger_labels.get(req.trigger_type, "REVIEW")

    print("\n" + "─" * 65)
    print(f"  {label}  [ID: {req.id}]")
    print("─" * 65)
    print(f"  {req.title}")
    if req.description:
        print(f"\n  {req.description}")
    if req.context:
        print("\n  Context:")
        for k, v in req.context.items():
            v_str = str(v)
            if len(v_str) > 120:
                v_str = v_str[:120] + "..."
            print(f"    {k}: {v_str}")
    print()


# ── Convenience factory functions ─────────────────────────────────────────────

async def pre_action_approval(
    action_name: str,
    action_details: str,
    context: dict | None = None,
) -> tuple[bool, str]:
    """
    Chapter 4.5 — Pre-action approval gate.
    Use before any irreversible action.
    """
    return await request_human_approval(
        title=f"Approval required: {action_name}",
        description=action_details,
        trigger_type=HITLTriggerType.PRE_ACTION_APPROVAL,
        context=context,
        options=["approve", "reject"],
    )


async def confidence_threshold_check(
    conflict_description: str,
    option_a: str,
    option_b: str,
) -> tuple[bool, str]:
    """
    Chapter 4.5 — Confidence threshold trigger.
    Use when agent finds conflicting data and can't determine which is accurate.
    """
    return await request_human_approval(
        title="Conflicting data — human judgment needed",
        description=conflict_description,
        trigger_type=HITLTriggerType.CONFIDENCE_THRESHOLD,
        context={"Option A": option_a, "Option B": option_b},
        options=["option_a", "option_b", "skip"],
    )


async def output_review(
    output_summary: str,
    full_output: str | None = None,
) -> tuple[bool, str]:
    """
    Chapter 4.5 — Output review gate.
    Used for staged trust-building. Remove as trust is established.
    """
    ctx: dict = {"Summary": output_summary}
    if full_output:
        ctx["Preview"] = full_output[:500] + ("..." if len(full_output) > 500 else "")

    return await request_human_approval(
        title="Output review — approve to proceed",
        description="Please review the agent output before it proceeds to the next phase.",
        trigger_type=HITLTriggerType.OUTPUT_REVIEW,
        context=ctx,
        options=["approve", "edit", "reject"],
    )


async def scope_escalation(
    reason: str,
    original_scope: str,
    unexpected_element: str,
) -> tuple[bool, str]:
    """
    Chapter 4.5 — Scope escalation.
    Always triggered when a task grows beyond its original scope.
    """
    return await request_human_approval(
        title="🚨 Scope escalation — task grew beyond defined boundaries",
        description=reason,
        trigger_type=HITLTriggerType.SCOPE_ESCALATION,
        context={
            "Original scope": original_scope,
            "Unexpected element": unexpected_element,
        },
        options=["expand_scope", "stay_in_scope", "abort"],
    )
