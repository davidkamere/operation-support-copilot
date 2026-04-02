# Customer Escalation & Resolution Copilot

A support operations copilot for high-volume teams that helps triage incoming tickets, retrieve likely solutions, decide whether to auto-resolve or escalate, and generate internal support outputs for faster human follow-up.

## What it does

- Parses incoming tickets into:
  - category
  - urgency
  - product area
  - summary
  - missing information
- Retrieves ranked candidate solutions from a SQLite knowledge base
- Looks up:
  - prior customer ticket history
  - similar past resolved/escalated cases
- Applies support rules for:
  - customer tier
  - severity / urgency
  - repeated failure patterns
  - known safe resolutions
- Chooses one of:
  - `auto_resolve`
  - `clarify`
  - `escalate`
- Generates:
  - customer-facing reply
  - internal support note
  - human handoff packet
  - management summary
- Displays an operations dashboard with aggregate support metrics

## Workflow Diagram
The app uses **LangGraph** to orchestrate the following flow:
1. **Intake**: `SupportAgents.parse_ticket` extracts structured data (category, urgency).
2. **Retrieve**: `database.py` fetches candidate solutions and similar historical cases.
3. **Decide**: `SupportAgents` applies SLA policies or LLM logic to choose `auto_resolve`, `clarify`, or `escalate`.
4. **Write**: `SupportAgents.draft_resolution` generates customer replies and internal handoff packets.

## Architecture

The project is split into focused modules:

- `config.py`
  - environment and LLM configuration
- `schemas.py`
  - structured models and graph state
- `database.py`
  - SQLite schema, seed data, retrieval, history, and reporting queries
- `agents.py`
  - parser, decision, and writer agent logic
- `copilot.py`
  - LangGraph orchestration
- `reporting.py`
  - dashboard and UI rendering helpers
- `app.py`
  - Gradio interface

## Key features

### Smarter retrieval
Retrieval goes beyond simple category matching and uses:
- weighted title overlap
- weighted tag overlap
- content overlap
- synonym expansion
- category boosting
- similar prior ticket lookup

### SLA-aware escalation
The copilot uses rule-based escalation before falling back to the LLM, including:
- automatic escalation for security and critical incidents
- enterprise high-severity routing
- escalation for repeated unresolved issues
- clarification when key details are missing
- auto-resolution for strong low-risk known fixes

### Human handoff packet
For escalated tickets, the system creates a structured internal escalation brief with:
- escalation reason
- customer impact
- what is known
- missing information
- candidate fixes checked
- similar past cases
- recommended next steps
- assigned team

### Support operations dashboard
The UI includes:
- KPI cards
- decision banner
- ticket review tab
- context tab
- handoff tab
- ops dashboard tab
- debug details tab

## Run locally


```bash
cd operation-support-system
source .venv/bin/activate
python app.py
```

If using OpenRouter:

```bash
export OPENROUTER_API_KEY=your_key_here
export OPENROUTER_MODEL=openai/gpt-4o-mini
```

Then open the local Gradio URL, usually:

- `http://127.0.0.1:7860`

## Example use cases

- urgent security escalation
- billing issues with known fixes
- repeated customer incidents requiring manual follow-up
- incomplete tickets that need clarification before escalation


