"""
config/llm_client.py
────────────────────
Unified LLM client that wraps both Anthropic and OpenAI behind a single
interface.  Set LLM_PROVIDER=anthropic or LLM_PROVIDER=openai in your .env.

Usage
-----
    from config.llm_client import get_client, chat

    response = await chat(
        messages=[{"role": "user", "content": "Hello"}],
        system="You are helpful.",
        tools=[...],          # optional — provider-normalised tool defs
    )
    # Returns: {"content": str, "tool_calls": list[dict], "raw": ...}
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv

load_dotenv()

# ── Provider selection ────────────────────────────────────────────────────────

PROVIDER = os.getenv("LLM_PROVIDER", "anthropic").lower()

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")


# ── Response dataclass ────────────────────────────────────────────────────────

@dataclass
class LLMResponse:
    """Normalised response from either provider."""
    content: str                        # text content (may be empty if tool-only)
    tool_calls: list[dict] = field(default_factory=list)  # [{name, arguments}]
    finish_reason: str = "stop"
    raw: Any = None                     # the raw provider response


# ── Anthropic backend ─────────────────────────────────────────────────────────

def _anthropic_tools_format(tools: list[dict]) -> list[dict]:
    """Convert generic tool defs to Anthropic format."""
    anthropic_tools = []
    for t in tools:
        anthropic_tools.append({
            "name": t["name"],
            "description": t.get("description", ""),
            "input_schema": t.get("parameters", {"type": "object", "properties": {}}),
        })
    return anthropic_tools


async def _anthropic_chat(
    messages: list[dict],
    system: str,
    tools: list[dict],
    max_tokens: int,
    temperature: float,
) -> LLMResponse:
    try:
        import anthropic
    except ImportError:
        raise ImportError("Run: pip install anthropic")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY not set in environment")

    client = anthropic.AsyncAnthropic(api_key=api_key)

    kwargs: dict[str, Any] = dict(
        model=ANTHROPIC_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=messages,
        temperature=temperature,
    )
    if tools:
        kwargs["tools"] = _anthropic_tools_format(tools)

    resp = await client.messages.create(**kwargs)

    text_parts = [b.text for b in resp.content if b.type == "text"]
    content = "\n".join(text_parts)

    tool_calls = []
    for b in resp.content:
        if b.type == "tool_use":
            tool_calls.append({"name": b.name, "arguments": b.input, "id": b.id})

    return LLMResponse(
        content=content,
        tool_calls=tool_calls,
        finish_reason=resp.stop_reason or "stop",
        raw=resp,
    )


# ── OpenAI backend ────────────────────────────────────────────────────────────

def _openai_tools_format(tools: list[dict]) -> list[dict]:
    """Convert generic tool defs to OpenAI function-calling format."""
    openai_tools = []
    for t in tools:
        openai_tools.append({
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t.get("description", ""),
                "parameters": t.get("parameters", {"type": "object", "properties": {}}),
            },
        })
    return openai_tools


async def _openai_chat(
    messages: list[dict],
    system: str,
    tools: list[dict],
    max_tokens: int,
    temperature: float,
    response_schema: object
) -> LLMResponse:
    try:
        from openai import AsyncOpenAI
    except ImportError:
        raise ImportError("Run: pip install openai")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not set in environment")

    client = AsyncOpenAI(api_key=api_key)

    all_messages = [{"role": "system", "content": system}] + messages

    kwargs: dict[str, Any] = dict(
        model=OPENAI_MODEL,
        max_tokens=max_tokens,
        messages=all_messages,
        temperature=temperature,
        response_format=response_schema
    )
    if tools:
        kwargs["tools"] = _openai_tools_format(tools)
        kwargs["tool_choice"] = "auto"

    resp = await client.chat.completions.create(**kwargs)
    msg = resp.choices[0].message

    content = msg.content or ""
    tool_calls = []
    if msg.tool_calls:
        for tc in msg.tool_calls:
            tool_calls.append({
                "name": tc.function.name,
                "arguments": json.loads(tc.function.arguments),
                "id": tc.id,
            })

    return LLMResponse(
        content=content,
        tool_calls=tool_calls,
        finish_reason=resp.choices[0].finish_reason,
        raw=resp,
    )


# ── Public API ────────────────────────────────────────────────────────────────

async def chat(
    messages: list[dict],
    system: str = "You are a helpful assistant.",
    tools: list[dict] | None = None,
    max_tokens: int = 4096,
    temperature: float = 0.2,
    response_schema: object = None
) -> LLMResponse:
    """
    Send a chat request to the configured provider.

    Parameters
    ----------
    messages   : Conversation history. Each dict has "role" and "content".
    system     : System prompt string.
    tools      : Optional list of tool definitions in generic format:
                 [{"name": ..., "description": ..., "parameters": {...}}]
    max_tokens : Maximum tokens in the response.
    temperature: Sampling temperature.

    Returns
    -------
    LLMResponse with .content (str) and .tool_calls (list[dict]).
    """
    tools = tools or []
    if PROVIDER == "openai":
        return await _openai_chat(messages, system, tools, max_tokens, temperature, response_schema)
    else:
        return await _anthropic_chat(messages, system, tools, max_tokens, temperature, response_schema)


def get_provider_name() -> str:
    return PROVIDER


def get_model_name() -> str:
    return OPENAI_MODEL if PROVIDER == "openai" else ANTHROPIC_MODEL
