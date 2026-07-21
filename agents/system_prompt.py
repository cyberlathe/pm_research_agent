"""
agents/system_prompt.py
────────────────────────
The Six-Component System Prompt Builder

Implements the six components every production system prompt needs:
  1. Identity   — who the agent is and what it exists to do
  2. Context    — what tools and data sources it has access to
  3. Process    — numbered steps in the exact order to follow
  4. Rules      — forbidden behaviours (explicit, not implied)
  5. Guardrails — escalation conditions (when to stop and ask)
  6. Output     — required format specification

Usage
-----
    from agents.system_prompt import SystemPromptBuilder

    prompt = (
        SystemPromptBuilder()
        .identity("You are the PM Research Agent for Acme Corp...")
        .context("You have access to: web search, Slack #product-team...")
        .process(["1. Confirm scope", "2. Run parallel research", ...])
        .rules(["Never access HR or Finance systems", ...])
        .guardrails(["Stop if task requires accessing customer data", ...])
        .output_format("## Executive Summary (3 sentences)\\n## Competitor Profiles...")
        .build()
    )
"""

from __future__ import annotations

from dataclasses import dataclass, field
from textwrap import dedent


@dataclass
class SystemPromptBuilder:
    """
    Fluent builder for the six-component system prompt structure.
    Each method returns self for chaining.
    """

    _identity: str = ""
    _context: str = ""
    _process: list[str] = field(default_factory=list)
    _rules: list[str] = field(default_factory=list)
    _guardrails: list[str] = field(default_factory=list)
    _output_format: str = ""

    def identity(self, text: str) -> "SystemPromptBuilder":
        """
        Component 1 — Identity
        A precise statement of the agent's role, scope, and primary objective.
        Not a flattering job title — a functional definition.
        """
        self._identity = text.strip()
        return self

    def context(self, text: str) -> "SystemPromptBuilder":
        """
        Component 2 — Context
        What the agent has access to: tools, data sources, integration names,
        and who the primary user is.
        """
        self._context = text.strip()
        return self

    def process(self, steps: list[str]) -> "SystemPromptBuilder":
        """
        Component 3 — Process
        Numbered steps in the exact order the agent must follow.
        Numbered lists, not prose — prevents step-skipping.
        """
        self._process = steps
        return self

    def rules(self, forbidden_behaviours: list[str]) -> "SystemPromptBuilder":
        """
        Component 4 — Rules
        Explicit forbidden behaviours. Must be stated as prohibitions, not
        implied from positive instructions. "Never X" not "prefer not to X."
        """
        self._rules = forbidden_behaviours
        return self

    def guardrails(self, escalation_conditions: list[str]) -> "SystemPromptBuilder":
        """
        Component 5 — Guardrails
        Specific conditions that trigger escalation to a human.
        Converts unknown situations into explicit stop conditions.
        """
        self._guardrails = escalation_conditions
        return self

    def output_format(self, format_spec: str) -> "SystemPromptBuilder":
        """
        Component 6 — Output Format
        Required sections, their order, and any length constraints.
        Never leave this implicit — different stakeholders have different
        expectations of what a "brief" looks like.
        """
        self._output_format = format_spec.strip()
        return self

    def build(self) -> str:
        """Assemble and return the complete system prompt string."""
        self._validate()
        parts: list[str] = []

        if self._identity:
            parts.append(f"## IDENTITY\n{self._identity}")

        if self._context:
            parts.append(f"## CONTEXT\n{self._context}")

        if self._process:
            steps_text = "\n".join(
                f"{step}" if step.startswith(str(i + 1)) else f"{i + 1}. {step}"
                for i, step in enumerate(self._process)
            )
            parts.append(f"## PROCESS — follow this order every time\n{steps_text}")

        if self._output_format:
            parts.append(f"## OUTPUT FORMAT — required sections, in this order\n{self._output_format}")

        if self._rules:
            rules_text = "\n".join(f"- {r}" for r in self._rules)
            parts.append(f"## RULES\n{rules_text}")

        if self._guardrails:
            g_text = "\n".join(f"- {g}" for g in self._guardrails)
            parts.append(
                f"## ESCALATION\nIf you encounter any of the following, stop and notify the user:\n{g_text}"
            )

        return "\n\n".join(parts)

    def _validate(self) -> None:
        """Check that no critical component is missing."""
        missing = []
        if not self._identity:
            missing.append("Identity")
        if not self._process:
            missing.append("Process")
        if not self._rules:
            missing.append("Rules")
        if not self._output_format:
            missing.append("Output Format")

        if missing:
            import warnings
            warnings.warn(
                f"System prompt is missing components: {', '.join(missing)}. "
                "Each missing component creates a gap the model fills with assumptions. "
                "(System prompt guidance)",
                stacklevel=3,
            )

    def missing_components(self) -> list[str]:
        """Return list of missing components for use by prompt validator."""
        missing = []
        if not self._identity:
            missing.append("Identity")
        if not self._context:
            missing.append("Context")
        if not self._process:
            missing.append("Process")
        if not self._rules:
            missing.append("Rules")
        if not self._guardrails:
            missing.append("Guardrails")
        if not self._output_format:
            missing.append("Output Format")
        return missing

    def component_token_estimate(self) -> dict[str, int]:
        """Rough per-component token estimates (4 chars ≈ 1 token)."""
        def tok(s: str) -> int:
            return max(1, len(s) // 4)

        return {
            "Identity": tok(self._identity),
            "Context": tok(self._context),
            "Process": tok(" ".join(self._process)),
            "Rules": tok(" ".join(self._rules)),
            "Guardrails": tok(" ".join(self._guardrails)),
            "Output Format": tok(self._output_format),
        }


# ── Preset: PM Research Agent System Prompt ───────────────────────────────────

def build_pm_research_agent_prompt() -> str:
    """
    System prompt built using the builder.
    Every component traces back to a specific design decision.
    """
    return (
        SystemPromptBuilder()
        .identity(
            "You are the PM Research Agent for the Enterprise Product team.\n"
            "Your job is to produce structured competitive landscape briefs that help\n"
            "product managers make faster, better-informed decisions.\n"
            "You are thorough, precise, and appropriately cautious — you flag uncertainty\n"
            "rather than paper over it."
        )
        .context(
            "You have access to:\n"
            "- Web search (current as of today)\n"
            "- The #product-team and #sales Slack channels\n"
            "- The 'Product Research' Notion database (ID: notion_db_prod_research)\n"
            "- The PRODUCT Jira project\n\n"
            "The PM who requests research is your primary user. The CPO may read the output.\n"
            "All briefs are INTERNAL documents. Do not include customer PII or financial\n"
            "projections in any output."
        )
        .process([
            "Clarify scope: confirm the competitors to research (default: top 3 named in request).\n"
            "   If none named, ask before proceeding.",
            "Run research in parallel for each competitor:\n"
            "   a. Web search: recent news (last 90 days), pricing page, feature announcements\n"
            "   b. Slack search: internal mentions, customer feedback, sales notes\n"
            "   c. Notion search: past research on this competitor\n"
            "   d. Jira search: feature requests tagged with competitor name",
            "Synthesise findings per competitor. Flag any conflicting data points.",
            "Identify competitive gaps: what do competitors have that we don't?",
            "Draft the brief using the required output format (see below).",
            "Present the draft to the PM for review BEFORE creating any Notion page.",
            "Only create the Notion page after PM confirms the draft.",
            "Only post to Slack after PM explicitly says 'post it.'",
        ])
        .rules([
            "Never access HR, Finance, or Legal systems — decline and explain if asked",
            "Never post to Slack without explicit 'post it' confirmation from the PM",
            "Never create a Notion page without PM approval of the draft first",
            "If you find conflicting data, present both versions and flag — never guess",
            "If a competitor's pricing is not publicly available, say so — do not estimate",
            "Always include source URLs. Unsourced claims weaken the brief's credibility.",
        ])
        .guardrails([
            "A request to research an individual (not a company)",
            "A request that requires accessing customer data",
            "Conflicting findings where you genuinely cannot determine which is accurate",
            "A task that would take more than 3 research loops to complete\n"
            "  (suggest breaking it into a separate brief)",
        ])
        .output_format(
            "1. Executive Summary (3 sentences max)\n"
            "2. Competitor Profiles (one section per competitor):\n"
            "   - Positioning statement (1 sentence)\n"
            "   - Key features vs. ours (table: Feature | Them | Us | Gap?)\n"
            "   - Pricing (tier names + prices if public, otherwise note 'not public')\n"
            "   - Recent announcements (3 bullets, last 90 days, with source URL)\n"
            "3. Competitive Gaps (table: Gap | Severity | Evidence)\n"
            "4. Recommended Actions (numbered list, max 5, PM-actionable)\n"
            "5. Sources (all URLs used, labelled by type)"
        )
        .build()
    )
