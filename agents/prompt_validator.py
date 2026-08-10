"""
agents/prompt_validator.py
───────────────────────────
The Six Prompt Pitfalls

Automated checker that scans a system prompt for the six pitfalls that make
agents unpredictable:

  Pitfall 1: Vague identity        — no clear role/scope definition
  Pitfall 2: Missing forbidden behaviours — no explicit "never do X" rules
  Pitfall 3: Prose instead of steps — unordered narrative process description
  Pitfall 4: No escalation conditions — nothing tells agent when to stop
  Pitfall 5: Implicit output format — "a good brief" instead of named sections
  Pitfall 6: Bloated prompt        — excessive length / redundant instructions

Usage
-----
    from agents.prompt_validator import validate_prompt, print_report

    report = validate_prompt(my_system_prompt)
    print_report(report)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


# ── Sin Definitions ───────────────────────────────────────────────────────────

@dataclass
class Sin:
    number: int
    name: str
    description: str


PITFALLS: list[Sin] = [
    Sin(1, "Vague Identity",
        "No clear role or scope definition. Agent can't know what it is or what it's for."),
    Sin(2, "Missing Forbidden Behaviours",
        "No explicit 'Never do X' rules. Agent fills gaps with assumptions, often wrong ones."),
    Sin(3, "Prose Instead of Steps",
        "Process described as narrative prose, not numbered steps. Agent can skip steps or reorder."),
    Sin(4, "No Escalation Conditions",
        "Nothing tells the agent when to stop and ask for help. Unknown situations become guesses."),
    Sin(5, "Implicit Output Format",
        "Output format not specified. Inconsistent structure, unusable in downstream systems."),
    Sin(6, "Bloated Prompt",
        "Excessive length or repetition consumes context window and creates instruction conflicts."),
]


# ── Detection Heuristics ──────────────────────────────────────────────────────

_IDENTITY_KEYWORDS = re.compile(
    r"\b(you are|your role|your job|your purpose|your function|identity)\b",
    re.IGNORECASE,
)
_FORBIDDEN_KEYWORDS = re.compile(
    r"\b(never|do not|don't|must not|prohibited|forbidden|not allowed|avoid)\b",
    re.IGNORECASE,
)
_NUMBERED_STEP = re.compile(r"^\s*(\d+[\.\)]|\-|\*)\s+\S", re.MULTILINE)
_ESCALATION_KEYWORDS = re.compile(
    r"\b(escalate|stop and|pause|ask.*before|if you encounter|notify|flag|cannot determine)\b",
    re.IGNORECASE,
)
_OUTPUT_FORMAT_KEYWORDS = re.compile(
    r"\b(output format|format|section|structure|required sections|in this order|template)\b",
    re.IGNORECASE,
)
_HEADING_SECTIONS = re.compile(r"^#{1,3}\s+\S", re.MULTILINE)


def _token_estimate(text: str) -> int:
    return max(1, len(text) // 4)


def _has_numbered_steps(text: str) -> bool:
    """True if there are at least 3 numbered/bulleted items."""
    matches = _NUMBERED_STEP.findall(text)
    return len(matches) >= 3


def _section_count(text: str) -> int:
    """Count how many ## or ### headings are present."""
    return len(_HEADING_SECTIONS.findall(text))


# ── Report ────────────────────────────────────────────────────────────────────

@dataclass
class SinViolation:
    sin: Sin
    evidence: str
    severity: str  # "warning" | "error"
    suggestion: str


@dataclass
class ValidationReport:
    prompt: str
    violations: list[SinViolation] = field(default_factory=list)
    passed: list[Sin] = field(default_factory=list)
    token_estimate: int = 0

    @property
    def score(self) -> int:
        """Quality score: 6 = perfect (no pitfalls), 0 = all pitfalls present."""
        errors = sum(1 for v in self.violations if v.severity == "error")
        warnings = sum(1 for v in self.violations if v.severity == "warning")
        return max(0, 6 - errors - (warnings // 2))

    @property
    def grade(self) -> str:
        s = self.score
        if s == 6:
            return "A — Production ready"
        elif s >= 5:
            return "B — Minor issues"
        elif s >= 4:
            return "C — Needs improvement"
        elif s >= 2:
            return "D — Significant gaps"
        else:
            return "F — Do not ship"


# ── Validator ─────────────────────────────────────────────────────────────────

def validate_prompt(system_prompt: str) -> ValidationReport:
    """
    Scan a system prompt for the six pitfalls.

    Returns a ValidationReport with per-pitfall findings and an overall score.
    """
    report = ValidationReport(
        prompt=system_prompt,
        token_estimate=_token_estimate(system_prompt),
    )

    # Pitfall 1: Vague Identity
    if _IDENTITY_KEYWORDS.search(system_prompt):
        report.passed.append(PITFALLS[0])
    else:
        report.violations.append(SinViolation(
            sin=PITFALLS[0],
            evidence="No identity statement found ('you are', 'your role', etc.)",
            severity="error",
            suggestion=(
                "Add a ## IDENTITY section: 'You are [role] for [org]. "
                "Your job is to [specific objective]. You are [key trait]."
            ),
        ))

    # Pitfall 2: Missing Forbidden Behaviours
    forbidden_matches = _FORBIDDEN_KEYWORDS.findall(system_prompt)
    if len(forbidden_matches) >= 2:
        report.passed.append(PITFALLS[1])
    elif len(forbidden_matches) == 1:
        report.violations.append(SinViolation(
            sin=PITFALLS[1],
            evidence=f"Only {len(forbidden_matches)} prohibition found. "
                     "Most agents need at least 3-5 explicit 'Never do X' rules.",
            severity="warning",
            suggestion=(
                "Add a ## RULES section with explicit prohibitions: "
                "'Never access [system]', 'Never post without [approval]', etc."
            ),
        ))
    else:
        report.violations.append(SinViolation(
            sin=PITFALLS[1],
            evidence="No explicit prohibitions found in the prompt.",
            severity="error",
            suggestion=(
                "Add a ## RULES section. Every implied constraint must be stated explicitly. "
                "What would a new hire not know to avoid without being told?"
            ),
        ))

    # Pitfall 3: Prose Instead of Steps
    if _has_numbered_steps(system_prompt):
        report.passed.append(PITFALLS[2])
    else:
        # Check if there's a process section that's narrative
        process_match = re.search(
            r"(process|steps?|workflow|procedure)[:\s]+(.*?)(\n\n|\Z)",
            system_prompt, re.IGNORECASE | re.DOTALL,
        )
        evidence = (
            "Process appears to be described as prose rather than numbered steps."
            if process_match else
            "No process section found at all."
        )
        report.violations.append(SinViolation(
            sin=PITFALLS[2],
            evidence=evidence,
            severity="error",
            suggestion=(
                "Add a ## PROCESS section with numbered steps: "
                "'1. Clarify scope\\n2. Research\\n3. Synthesise...'"
            ),
        ))

    # Pitfall 4: No Escalation Conditions
    if _ESCALATION_KEYWORDS.search(system_prompt):
        report.passed.append(PITFALLS[3])
    else:
        report.violations.append(SinViolation(
            sin=PITFALLS[3],
            evidence="No escalation or stop conditions found.",
            severity="error",
            suggestion=(
                "Add a ## ESCALATION section: "
                "'If you encounter [condition], stop and notify [person].'"
            ),
        ))

    # Pitfall 5: Implicit Output Format
    has_format = _OUTPUT_FORMAT_KEYWORDS.search(system_prompt)
    has_sections = _section_count(system_prompt) >= 2 or bool(
        re.search(r"(executive summary|section \d|required sections)", system_prompt, re.IGNORECASE)
    )
    if has_format and has_sections:
        report.passed.append(PITFALLS[4])
    elif has_format:
        report.violations.append(SinViolation(
            sin=PITFALLS[4],
            evidence="Output format is mentioned but sections are not named explicitly.",
            severity="warning",
            suggestion=(
                "Name every required section in order: "
                "'1. Executive Summary\\n2. Competitor Profiles\\n3. Gap Analysis'"
            ),
        ))
    else:
        report.violations.append(SinViolation(
            sin=PITFALLS[4],
            evidence="No output format specification found.",
            severity="error",
            suggestion=(
                "Add a ## OUTPUT FORMAT section with every required section named, "
                "ordered, and with length constraints where relevant."
            ),
        ))

    # Pitfall 6: Bloated Prompt
    tokens = report.token_estimate
    if tokens > 1500:
        report.violations.append(SinViolation(
            sin=PITFALLS[5],
            evidence=(
                f"Prompt is approximately {tokens} tokens. "
                "Prompts over 1,500 tokens risk conflicting instructions and wasted context."
            ),
            severity="warning",
            suggestion=(
                "Review for redundancy. Remove any instruction implied by a more general one. "
                "Target: under 800 tokens for most agents."
            ),
        ))
    elif tokens > 800:
        report.violations.append(SinViolation(
            sin=PITFALLS[5],
            evidence=(
                f"Prompt is approximately {tokens} tokens. "
                "Consider tightening — each extra instruction can create precedence conflicts."
            ),
            severity="warning",
            suggestion="Aim for under 800 tokens. Remove decorative or repetitive language.",
        ))
    else:
        report.passed.append(PITFALLS[5])

    return report


# ── Pretty Print ──────────────────────────────────────────────────────────────

def print_report(report: ValidationReport) -> None:
    """Print a formatted validation report."""
    print("\n" + "═" * 65)
    print("  PROMPT VALIDATOR — Six-Sin Check")
    print("═" * 65)
    print(f"  Prompt length : ~{report.token_estimate} tokens")
    print(f"  Score         : {report.score}/6")
    print(f"  Grade         : {report.grade}")

    if report.passed:
        print(f"\n  ✓ PASSED ({len(report.passed)}/6):")
        for sin in report.passed:
            print(f"    ✓ Sin {sin.number}: {sin.name}")

    if report.violations:
        print(f"\n  ✗ VIOLATIONS ({len(report.violations)}):")
        for v in report.violations:
            icon = "✗" if v.severity == "error" else "⚠"
            print(f"\n    {icon} Sin {v.sin.number}: {v.sin.name}  [{v.severity.upper()}]")
            print(f"       Evidence  : {v.evidence}")
            print(f"       Fix       : {v.suggestion}")

    print("\n" + "═" * 65 + "\n")
