# PM Research Agent Implementation

A complete implementation of every concept from *The Agentic Systems Playbook — Designing Agentic Workflows*.

## What's Implemented

| Section | Implementation |
|---|---|
| Autonomy Ladder | `agents/autonomy.py` — 5-level ladder with blast radius + reversibility assessment |
| System Prompt Design | `agents/system_prompt.py` — 6-component prompt builder (Identity, Context, Process, Rules, Guardrails, Output) |
| Six Prompt Pitfalls | `agents/prompt_validator.py` — automated prompt quality checker |
| Orchestration Patterns | `orchestration/` — Sequential, Parallel, Hierarchical, Event-driven |
| Human-in-the-Loop | `hitl/` — 4 HITL trigger types with review queue |
| PM Research Agent | `agents/pm_research_agent.py` — full 6-phase workflow |
| Five Design Questions | `agents/design_framework.py` — pre-build checklist |

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure your LLM provider
Copy `.env.example` to `.env` and add your key:

```bash
cp .env.example .env
# Edit .env and set either ANTHROPIC_API_KEY or OPENAI_API_KEY
```

### 3. Choose your provider
Set `LLM_PROVIDER=anthropic` or `LLM_PROVIDER=openai` in `.env`.

## Running the Examples

### Run the PM Research Agent (full workflow)
```bash
python examples/run_pm_research_agent.py
```

### Run the design framework pre-build questionnaire
```bash
python examples/run_design_framework.py
```

### Validate a system prompt against the six pitfalls
```bash
python examples/run_prompt_validator.py
```

### Demo all orchestration patterns
```bash
python examples/run_orchestration_demo.py
```

### Run the autonomy ladder assessor
```bash
python examples/run_autonomy_assessor.py
```

## Project Layout

```
pm_research_agent/
├── config/
│   └── llm_client.py          # Unified Anthropic / OpenAI client
├── agents/
│   ├── autonomy.py            # 5-level autonomy ladder + assessor
│   ├── system_prompt.py       # 6-component prompt builder
│   ├── prompt_validator.py    # Six-pitfalls checker
│   ├── design_framework.py    # 5 pre-build design questions
│   └── pm_research_agent.py   # Full PM Research Agent
├── tools/
│   ├── base.py                # Tool base class with risk levels
│   ├── search_tools.py        # Web, Slack, Notion, Jira search
│   └── write_tools.py         # Notion page creation, Slack posting
├── orchestration/
│   ├── sequential.py          # Sequential orchestrator
│   ├── parallel.py            # Parallel orchestrator
│   ├── hierarchical.py        # Orchestrator + sub-agents
│   └── event_driven.py        # Trigger-based orchestrator
├── hitl/
│   ├── triggers.py            # 4 HITL trigger types
│   └── review_queue.py        # Review queue with approval flow
└── examples/
    ├── run_pm_research_agent.py
    ├── run_design_framework.py
    ├── run_prompt_validator.py
    ├── run_orchestration_demo.py
    └── run_autonomy_assessor.py
```
