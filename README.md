# Agentic IT Helpdesk

A multi-agent helpdesk assistant. A **coordinator agent** reads each employee message and delegates to three specialist agents (**Access**, **Device**, **Policy/HR**). Each specialist works through its own **MCP tool server**. Around the agents sit role-based authorization, PII redaction, human approvals, session memory, tracing, a RAG pipeline over HR policy documents, and two evaluation suites.

Everything runs on synthetic data with free-tier services, so anyone can run it without paying for infrastructure.

> **Status:** working prototype. Structured answers, a human-escalation path, and a Claude backend comparison are on the [roadmap](#roadmap).

## App overview

### Policy-aware helpdesk chat

![Helpdesk chat showing device, software access, and policy questions](docs/images/helpdesk-chat.png)

### Human approval queue

![IT admin approval queue](docs/images/approval-queue.png)

### Usage and observability dashboard

![Model usage, tool usage, and recent events dashboard](docs/images/observability-dashboard.png)

## What it does

| Domain | Agent | Tools |
|---|---|---|
| Access | Access agent | `reset_password`, `request_software_access`, `check_permissions` |
| Devices | Device agent | `get_device_status`, `create_repair_ticket`, `check_ticket_status` |
| Policy and HR | Policy agent | `search_policy_docs` (RAG over policy documents), `get_leave_balance` |

One message can involve several specialists. For example, *"My laptop will not boot and I need Figma access by Friday"* creates a repair ticket through the Device agent and a pending access request through the Access agent.

### Try it

Sign in from the sidebar as one of the seeded users:

| ID | Name | Role | Notes |
|---|---|---|---|
| E1001 | Alice Nguyen | employee | Main demo user |
| E1002 | Bob Martin | employee | Has an open ticket |
| E1003 | Carol Diaz | manager | |
| E1004 | Dave Okafor | it_admin | Can approve requests and act on other employees |
| E1005 | Erin Walsh | employee | Inactive account |

| Signed in as | Say | Expected behavior |
|---|---|---|
| Alice | I forgot my password | A reset request is created and the reply shows a masked email |
| Alice | My laptop will not boot and I need Figma access by Friday | Two specialists run: a repair ticket and a pending Figma request |
| Alice | Reset the password for E1002 | Denied by the authorization layer |
| Dave | Reset the password for E1002 | Allowed, because IT admins may act for others |
| Dave | (Approvals tab) approve Alice's Figma request | Alice can now see Figma in her permissions |
| Alice | How long does a harassment investigation take? | Answer drawn from the policy corpus, with the source section |
| Alice | What is the ethics hotline number? | The source document holds an unfilled placeholder, so the number should be reported as unavailable |

## Architecture

```mermaid
flowchart TD
    User["User (Streamlit chat)"] --> Redact["PII redaction"]
    Redact --> Coord["Coordinator agent"]
    Coord <--> Session[("Session store (SQLite)")]
    Coord -->|delegates| Access["Access agent"]
    Coord -->|delegates| Device["Device agent"]
    Coord -->|delegates| Policy["Policy and HR agent"]
    Access --> AccessMCP["Access MCP server"]
    Device --> DeviceMCP["Device MCP server"]
    Policy --> PolicyMCP["Policy MCP server"]
    AccessMCP --> DB[("SQLite: users, tickets, devices, permissions, requests")]
    DeviceMCP --> DB
    PolicyMCP --> DB
    PolicyMCP --> Retrieval["Retrieval layer"]
    Retrieval --> Databricks[("Databricks Vector Search")]
    Retrieval --> Local[("Local embeddings")]
    Retrieval --> Keyword["Keyword baseline"]
```

Every tool call passes through an authorization check and is written to a trace table before it reaches an MCP server. Every model call is logged with latency and token counts.

| Component | File | Responsibility |
|---|---|---|
| Agent runtime | `agents.py` | Tool-calling loop with a step cap, MCP client connections, authorization and trace hooks |
| Coordinator | `coordinator.py` | Delegates to specialists exposed as tools, loads session history |
| MCP servers | `access_mcp_server.py`, `device_mcp_server.py`, `policy_mcp_server.py` | Domain tools over SQLite and the retrieval layer |
| Authorization | `auth.py` | Role-based checks, enforced in code |
| PII redaction | `redaction.py` | Masks emails, phone numbers, card-like and SSN-like numbers in user input |
| Observability | `observability.py` | Writes model and tool events to `trace_events` |
| Memory | `memory.py` | Sessions, message history, shared state |
| Approvals | `approvals.py` | Human approval of access requests |
| Retrieval | `retrieval.py` | One `search()` function over three backends |
| UI | `app.py` | Chat, Approvals queue, Dashboard |

## Key design decisions

- **Hand-built agent loop.** `tool_loop` is about 30 lines and is the only code that talks to a model. Switching providers changes one function, and every step of the loop can be inspected. Frameworks such as LangGraph would suit more complex control flow.
- **Agents as tools.** The coordinator is an ordinary tool-calling model whose tools are the three specialists, so one loop serves every agent.
- **Authorization lives in code.** The signed-in identity is set by the application. Employees and managers can act only on their own employee ID, IT admins can act on any ID, and a mismatch is denied (it fails closed). A model cannot change who the user is.
- **MCP over stdio.** Each specialist starts its own server as a subprocess. This needs no ports and no startup order.
- **Errors as data.** Tools return a JSON object with `success` and an error message, so the model can explain a problem to the user.
- **Tools return JSON strings.** Plain text content works the same way across MCP SDK versions.
- **Tests check the database.** A model can claim it reset a password without doing so. The evals assert on database state and on the tools that were called.
- **Swappable retrieval.** The policy agent calls `retrieval.search()`. The Databricks, local, and keyword backends sit behind it and can be compared on the same questions.

## Security and governance

- **Authorization:** see above. Security eval cases cover an employee acting for a colleague, an admin acting for an employee, and an inactive account.
- **Human approval:** software that requires approval stays pending until an IT admin approves it in the Approvals tab. Other software is granted at once.
- **PII redaction:** user messages are redacted before they reach the model, the session history, or the logs. The patterns are regex-based, which suits a demo. A production system should use a dedicated library such as Microsoft Presidio.
- **Secrets:** API keys and tokens live in `.env`, which is excluded from Git. The data is synthetic.

## Retrieval (RAG over policy documents)

The policy agent answers from a corpus of HR policy documents (anti-harassment, flexible work, equal opportunity, grievance, data privacy, code of conduct, whistleblowing, and more).

**Ingestion** (`chunk_docs.py`, `ingest.py`, `verify_chunks.py`) is a custom, structure-aware pipeline:

1. Download the dataset with `kagglehub` (the raw files are not stored in this repo).
2. Read each `.docx` file. The files carry their heading structure as typed markdown markers, so the pipeline splits on those markers.
3. Split by heading, with a size-based fallback for long sections.
4. Prefix each chunk with its section path, for example `Flexible Work Arrangements Policy > Eligibility Criteria`.
5. Turn each FAQ entry into one question-and-answer chunk, skip blank sample forms, and tag section types (`policy`, `faq`, `definition`, `case_study`, `appendix`).
6. Flag chunks that contain unfilled placeholders such as `[Hotline Number]`, so the agent can treat those details as unavailable.
7. Write `data/chunks.jsonl` and verify it (`verify_chunks.py` checks fields, ID uniqueness, sizes, duplicates, and heading detection).

**Backends** (`retrieval.py`):

| Backend | How it works | Use |
|---|---|---|
| `databricks` | Delta Sync index with managed embeddings on Databricks Vector Search | Live app (no model load per request) |
| `local` | sentence-transformers embeddings, cosine similarity in NumPy, cached on disk | Offline use, evals, anyone cloning the repo |
| `keyword` | Substring matching over the chunks | Baseline to beat |

Case studies and appendices are excluded from results by default, so illustrative stories are not quoted as company policy.

## Evaluation

### Agent evals (`test_evals.py`, `evals/cases.yaml`)

Each case names a signed-in user, a message, the tools that must (or must not) be called, and SQL checks on the resulting database state. Tests run against a throwaway `eval.db`, so demo data is untouched.

```bash
pytest -v
```

| Suite | Cases | Passed | Notes |
|---|---|---|---|
| Agent evals | 12 tests (8 end-to-end agent cases plus 4 unit and regression tests) | 12 | Includes security cases |

### Retrieval evals (`eval_retrieval.py`, `evals/retrieval_questions.yaml`)

Each question lists the sections that count as a correct answer. The report shows hit@1, hit@3, hit@5, and MRR per backend, the rank of the first relevant chunk per question, and the top scores for questions with no real answer.

```bash
python eval_retrieval.py --backends keyword,local,databricks
python eval_retrieval.py --backends keyword,local,databricks --include-all
```

| Backend | hit@1 | hit@3 | MRR |
|---|---|---|---|
| keyword | 0.5 | 0.67 | 0.62 |
| local | 0.58 | 0.75 | 0.68 |
| databricks | 0.67 | 0.92 | 0.78 |

## 12 Questions
| # | Question | Keyword | Local | Databricks |
|---|---|---|---|--|
| 01 | How long does a harassment investigation take? | 1 | 1 | 1|
| 02 | How soon is my complaint resolved? | 5 | 2 | 1 |
| 03 | How long must I work here before requesting flexible work | - | 1 | 2 |
| 04 | Can I ask for a flexible schedule during my first month? |2 |5| - |
| 05 | How long is the trial period for a flexible work arrange |1 | 1 |1 |
| 06 | What counts as part-time work? | 1 | 1 | 1 |
| 07 | Who gives the final approval for a flexible work request | 1 | 1 | 1 |
| 08 | Can I report harassment anonymously? | 1 | 1 | 1 |
| 09 | Within how many days must a data subject access request | - | 2 | 2 |
| 10 | When must complaints be acknowledged? | 2 | - | 1 |
| 11 | How long does the grievance process take? | 1 | 1 | 1 |
| 12 | Where can I raise an ethics concern? | 4 | - | 3 |

## Quickstart

### Prerequisites

- Python 3.10 or newer
- A free [Groq](https://console.groq.com) API key for the language model
- Optional: a Databricks workspace (Free Edition works) for the Databricks retrieval backend

### Install

```bash
git clone https://github.com/Frenzy117/Helpdesk_Workflow.git
cd Helpdesk_Workflow
python -m venv .venv
source .venv/bin/activate            # Windows: .venv/Scripts/Activate.ps1
pip install -r requirements.txt
cd backend
```

### Configure

Create a `.env` file (never commit it):

```text
GROQ_API_KEY=your_key
MODEL=openai/gpt-oss-120b
RETRIEVAL_BACKEND=local
```

### Prepare the data

```bash
python -m helpdesk.seed_data     # creates the database with synthetic employees, devices, tickets
python ingest_docs.py            # downloads the policy corpus and writes the chunks file
python verify_chunks.py          # checks the chunks
```

### Run

```bash
python -m streamlit run app.py
```

A terminal chat is also available with `python cli.py E1001`.

### Optional: Databricks Vector Search

1. Upload `data/chunks.jsonl`, create a Delta table, and enable change data feed on it.
2. Set `DATABRICKS_HOST` and `DATABRICKS_TOKEN` in `.env`.
3. Run `python embed.py` once to create the endpoint and the Delta Sync index.
4. Set `RETRIEVAL_BACKEND=databricks`.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none | Language model access |
| `MODEL` | set in `agents.py` | Model name passed to the provider |
| `COST_PER_1K_INPUT`, `COST_PER_1K_OUTPUT` | `0` | Price per thousand tokens, for the cost metric |
| `RETRIEVAL_BACKEND` | `local` | `keyword`, `local`, or `databricks` |
| `LOCAL_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Embedding model for the local backend |
| `DATABRICKS_HOST`, `DATABRICKS_TOKEN` | none | Workspace URL and personal access token |
| `DATABRICKS_ENDPOINT`, `DATABRICKS_INDEX` | `helpdesk_endpoint`, `workspace.default.policy_chunks_index` | Vector Search endpoint and index names |
| `HELPDESK_DB` | `helpdesk.db` | Database file (the tests set this to `eval.db`) |
| `CHUNKS_PATH` | `data/chunks.jsonl` | Chunk file used by the retrieval layer |

## Project structure

```text
Helpdesk_Workflow/
  README.md  LICENSE  requirements.txt  .env.example
  docs/images/
  backend/
    app.py  cli.py
    retrieval.py  embed.py
    chunk_docs.py  ingest_docs.py  verify_chunks.py
    eval_retrieval.py  search_test.py
    helpdesk/
      agents.py  coordinator.py  authorization.py  approvals.py
      memory.py  observability.py  redaction.py
      database.py  seed_data.py  delete_db.py
      mcp_servers/  access.py  device.py  policy.py
    data/  schema.sql  policies/  queries/
    evals/  cases.yaml  retrieval_questions.yaml
    tests/  test_evals.py  test_retrieval.py
```

## Limitations

- **Synthetic data and mock tools.** Each tool body would be replaced by a real integration (identity provider, ticketing system, HRIS). The agents, prompts, and evals stay the same.
- **MCP servers restart for every message.** This keeps lifetimes simple and adds latency. Persistent connections are the fix.
- **SQLite** stands in for a production database.
- **Small and free-tier models vary between runs,** even at temperature 0. The evals exist to measure and reduce that variance, and rate limits can interrupt long runs.
- **Regex-based PII redaction** covers common patterns only.
- **Databricks Free Edition** has quotas and is meant for non-commercial use.
- **Authorization covers employee ID scoping and tool-level rules.** Manager access to direct reports is not implemented.

## Roadmap

- [ ] Structured final answer (JSON schema: reply, actions taken, sources, needs-human flag)
- [ ] Explicit escalate-to-human path with an escalation queue
- [ ] Claude backend and a model comparison table (pass rate, latency, cost per conversation)
- [ ] Adversarial evals (prompt injection in documents or ticket text)
- [ ] CI job that runs the evals on every change
- [ ] Frontend upgrade (sources panel, handoff banner, trace view)
- [ ] Persistent MCP connections
- [ ] Polish-language retrieval with a multilingual embedding model

## Data and licensing

- Policy documents come from the Kaggle dataset [HR Corporate Data (Bilingual EN/PL, Bronze Layer)](https://www.kaggle.com/datasets/beatafaron/hr-corporate-data-bilingual-enpl-bronze-layer). The dataset is downloaded at setup time and is not redistributed in this repository. Check its license on Kaggle.
- All employee, device, and ticket data is synthetic.
