"""
tools/base.py
─────────────
Base class for all agent tools.  Every tool carries:
  - name + description (used in LLM tool definitions)
  - risk_level: "safe" | "careful" | "irreversible"
  - requires_hitl: whether this tool needs human approval before execution
  - parameters schema (JSON Schema dict)

A key principle: read-only first, write only after trust is established.
Risk levels map directly to HITL gate decisions.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

MOCK_TOOLS = os.getenv("MOCK_TOOLS", "true").lower() == "true"


class RiskLevel(str, Enum):
    SAFE = "safe"            # Read-only, no blast radius
    CAREFUL = "careful"      # Write, reversible, PM approval before execution
    IRREVERSIBLE = "irreversible"  # Cannot be undone — explicit confirm required


@dataclass
class ToolResult:
    success: bool
    data: Any
    error: str | None = None

    def __str__(self) -> str:
        if not self.success:
            return f"[ERROR] {self.error}"
        if isinstance(self.data, str):
            return self.data
        import json
        return json.dumps(self.data, indent=2)


class BaseTool(ABC):
    """
    Abstract base for all agent tools.

    Subclasses must implement:
      - name (property)
      - description (property)
      - parameters (property) → JSON Schema dict
      - _run(**kwargs) → ToolResult

    The public .run(**kwargs) method enforces HITL gating before execution.
    """

    risk_level: RiskLevel = RiskLevel.SAFE
    requires_hitl: bool = False

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @property
    @abstractmethod
    def parameters(self) -> dict: ...

    @abstractmethod
    async def _run(self, **kwargs) -> ToolResult: ...

    async def run(self, hitl_callback=None, **kwargs) -> ToolResult:
        """
        Execute the tool.  If requires_hitl is True and a callback is provided,
        the callback is invoked for human approval before execution.
        """
        if self.requires_hitl and hitl_callback is not None:
            approved = await hitl_callback(tool=self, kwargs=kwargs)
            if not approved:
                return ToolResult(
                    success=False,
                    data=None,
                    error=f"Tool '{self.name}' was not approved by human reviewer.",
                )
        return await self._run(**kwargs)

    def to_llm_definition(self) -> dict:
        """Return tool definition in the generic format expected by config.llm_client."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }

    def __repr__(self) -> str:
        return (
            f"<Tool:{self.name} risk={self.risk_level.value} "
            f"hitl={self.requires_hitl}>"
        )
