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

The application leverages **LangGraph** to create a state machine that orchestrates the entire support ticket lifecycle. Below is a detailed breakdown of the workflow:

```mermaid
graph TD
    A[New Ticket Submission] --> B[Intake Node]
    B --> C[Parse Ticket with LLM]
    C --> D[Update Database]
    D --> E[Retrieve Node]
    E --> F[Fetch Candidate Solutions]
    E --> G[Fetch Customer History]
    E --> H[Fetch Similar Cases]
    F --> I[Decide Node]
    G --> I
    H --> I
    I --> J{Apply Policy Rules}
    J -->|Rule Matches| K[Policy Decision]
    J -->|No Match| L[LLM Decision]
    K --> M[Update Ticket Status]
    L --> M
    M --> N[Write Node]
    N --> O[Draft Customer Reply]
    N --> P[Draft Internal Note]
    N --> Q[Generate Handoff Packet]
    N --> R[Create Management Summary]
    O --> S[Final Outputs]
    P --> S
    Q --> S
    R --> S
    S --> T[Dashboard Update]
```

### Detailed Node Descriptions

1. **Intake Node** (`copilot.intake`):
   - Receives raw ticket data (customer name, tier, subject, body)
   - Calls `SupportAgents.parse_ticket()` to extract structured metadata using LLM
   - Updates the database with parsed information
   - Logs the parsing action for audit trail

2. **Retrieve Node** (`copilot.retrieve`):
   - Queries the SQLite database for:
     - Ranked candidate solutions using weighted lexical search
     - Customer's prior ticket history
     - Similar resolved/escalated cases from historical tickets
   - Applies synonym expansion and IDF weighting for improved recall
   - Logs retrieval metrics

3. **Decide Node** (`copilot.decide`):
   - First attempts to apply deterministic business rules (`SupportAgents.policy_decision`)
   - Falls back to LLM reasoning (`SupportAgents.llm_decision`) when rules don't provide a clear path
   - Updates ticket status (resolved, escalated, needs_clarification)
   - Creates escalation records when necessary
   - Logs the decision with rationale and confidence

4. **Write Node** (`copilot.write_resolution`):
   - Generates audience-specific outputs using `SupportAgents.draft_resolution`:
     - **Customer Reply**: Professional, empathetic response tailored to the decision
     - **Internal Note**: Concise summary for support team continuity
     - **Handoff Packet**: Structured markdown brief for escalated tickets (includes escalation reason, impact, known information, missing details, candidate fixes, similar cases, next steps, assigned team)
     - **Management Summary**: High-level overview for leadership visibility
   - Logs all generated content for quality assurance

### State Management
The `SupportState` TypedDict maintains context throughout the graph execution, ensuring each node has access to:
- Original ticket data
- Parsed metadata
- Retrieved solutions and cases
- Decision details
- Drafted resolution components

This stateful approach enables seamless handoffs between nodes and provides comprehensive debugging information in the UI.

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

## Installation and Setup

### Prerequisites
- Python 3.10 or higher
- Git (for cloning the repository)
- API key from either:
  - [OpenAI](https://platform.openai.com/api-keys) (for direct OpenAI access)
  - [OpenRouter](https://openrouter.ai/keys) (for multi-provider access via OpenRouter)

### Step 1: Clone and Set Up Environment
```bash
git clone <repository-url>
cd operation-support-system
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
```

### Step 2: Install Dependencies
```bash
pip install -r requirements.txt
```

The `requirements.txt` includes:
- `langchain` & `langchain-openai`: For LLM orchestration and OpenAI integration
- `langgraph`: For building the state machine workflow
- `gradio`: For the web interface
- `python-dotenv`: For environment variable management
- `pydantic`: For data validation and schema definition

### Step 3: Configure API Keys
Create a `.env` file in the project root with your preferred configuration:

**Option A: Using OpenRouter (recommended for flexibility)**
```bash
OPENROUTER_API_KEY=your_openrouter_key_here
OPENROUTER_MODEL=openai/gpt-4o-mini  # or any OpenRouter-supported model
```

**Option B: Using OpenAI directly**
```bash
OPENAI_API_KEY=your_openai_key_here
OPENAI_MODEL=gpt-4o-mini  # or gpt-4-turbo, gpt-3.5-turbo, etc.
```

### Step 4: Initialize the Database
The application automatically initializes the SQLite database (`support.db`) on first run, including seed solutions for common issues. No manual database setup is required.

### Step 5: Launch the Application
```bash
python app.py
```

Once running, open your browser to the displayed URL (typically `http://127.0.0.1:7860`).

## Testing the Workflow

1. **Submit a Sample Ticket**:
   - Fill in the customer name, tier, subject, and body
   - Click "Process Ticket" to trigger the full LangGraph pipeline

2. **Monitor the Dashboard**:
   - View real-time KPIs (total tickets, auto-resolution rate, open escalations)
   - Examine recent ticket activity
   - Track escalation team assignments

3. **Review Decision Details**:
   - Navigate through tabs to see parsed summaries, ranked solutions, similar cases, and handoff packets
   - Use the "Refresh Ops Dashboard" button to update metrics without processing a new ticket

## Troubleshooting

### Common Issues

**Database Errors**: Ensure the application has write permissions in the project directory to create/update `support.db`.

**LLM Connection Failures**: Verify your API keys are correctly set in the `.env` file and that you have sufficient credits with your provider.

**Module Import Errors**: Confirm all dependencies are installed with `pip list` and reinstall if necessary:
```bash
pip install --force-reinstall -r requirements.txt
```

**Gradio Interface Not Loading**: Check that port 7860 is available, or specify a different port:
```bash
python app.py --server_port 7861
```

### Getting Help
For additional support, review the debug details tab in the application interface, which provides full JSON outputs from each stage of the pipeline.

## Example use cases

- urgent security escalation
- billing issues with known fixes
- repeated customer incidents requiring manual follow-up
- incomplete tickets that need clarification before escalation


