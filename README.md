# Enterprise AI Knowledge Assistant & Workflow Automation

**Phase 3 · Intelligent document processing** — [Setup, architecture, test scenarios and cleanup](PHASE3.md)

Employees submit scans through Streamlit. FastAPI checks permissions, Azure Document Intelligence extracts fields, and Pydantic validates financial data. SQLite tracks duplicate submissions and manager decisions. Private Blob Storage holds cloud originals. The offline demo uses synthetic fixtures. Live Azure and n8n verification are separate deployment steps.

**YouTube walkthrough — Coming soon**
<!-- Replace the line above with [Watch the YouTube walkthrough](https://youtu.be/VIDEO_ID) once published. -->

[Step-by-step tutorial](TUTORIAL.md) · [Errors and fixes](TUTORIAL.md#errors-and-fixes) · [Automated tests](test_desk.py)

An employee asks whether a five-year-old laptop qualifies for replacement. The service desk cites [Equipment Replacement Policy §3.2](policies/equipment.txt), checks the assigned device and prepares a request. The employee confirms it, and a manager decides whether to approve it.

The same claim produces a different result for an employee with a two-year-old device. The inventory record determines eligibility. This lets an organization automate routine enquiries while keeping purchasing decisions under human control.

## Try the demo locally

Use Python 3.12, Git Bash and Docker Desktop with Linux containers. Run these commands from the repository root. A fresh setup uses fictional data and requires no Azure credentials.

```bash
# Create private lab keys once. Preserve existing configuration.
if [ ! -f .env ]; then py -3.12 setup_lab.py; fi
# Verify MODE=local and an empty HOOK_URL before the offline demo.
docker compose up -d --build api ui
docker compose exec api python -m pytest -q
```

Open [Employee desk](http://localhost:8501). Copy the relevant value from `.env` privately into **Lab access key**. Keep keys out of recordings.

| Role | Action | Expected result |
|---|---|---|
| ALICE | Ask “What is the laptop replacement policy?” | Four years, manager approval and §3.2 |
| BOB | Say “My laptop is five years old. Submit a replacement request.” | The two-year inventory record blocks the request |
| ALICE | Repeat Bob’s request and confirm under **Requests** | The draft becomes pending |
| MANAGER | Find the same ID and select **Approve** | Alice can refresh and see the approved decision |

If you plan to demonstrate n8n, configure it before confirming the draft. Only one pending or approved replacement is allowed per employee. Stop the services with `docker compose down`.

## How the application works

```mermaid
flowchart TD
    UI[Streamlit] --> API[FastAPI role checks]
    API --> Route{Request type}
    Route -->|Question in Azure mode| RAG[LangChain and ChromaDB]
    RAG --> Model[Azure OpenAI passage selection]
    Model --> Check[Verify quote and attach source]
    Model --> SQL[(SQLite)]
    Route -->|Service request| MCP[MCP business tools]
    MCP --> Draft[Validate and save draft]
    Draft --> SQL
    API --> Confirm[Employee confirmation]
    Confirm --> SQL
    Confirm --> Notify[n8n notification]
    Notify --> Inbox[Manager audit panel]
    API --> Review[Manager decision]
    Review --> SQL
```

**Local mode** uses keyword search and real MCP calls. **Azure mode** adds LangGraph routing, embeddings, semantic search and structured passage selection. Both use Python rules to choose business actions. n8n is optional in either mode.

## Engineering decisions

| Business need | Implementation | Code |
|---|---|---|
| Verify policy advice | Retrieve two candidate sections and accept a quotation only when it matches a retrieved passage | [cloud.py](cloud.py) |
| Limit access to employee records | FastAPI supplies the authenticated identity to a scoped MCP process | [api.py](api.py), [bridge.py](bridge.py), [server.py](server.py) |
| Prevent accidental submissions | Recheck eligibility and request state inside a SQLite transaction | [core.py](core.py) |
| Preserve requests during outages | Track notification delivery separately from the manager’s decision | [core.py](core.py) |
| Monitor AI costs | Estimate before each call and calculate expenditure from reported token counts | [cloud.py](cloud.py), [ui.py](ui.py) |
| Check changes before release | GitHub Actions runs tests and builds the Docker image on pushes and pull requests | [CI workflow](.github/workflows/check.yml) |

## Validation and limits

Ten offline tests cover citations, missing information, role separation, equipment age, leave limits, repeated confirmations, routing, webhook failure, input restrictions and budget checks. The [tutorial](TUTORIAL.md) includes a separate six-question evaluation for live Azure retrieval.

This single-machine prototype uses fictional records, shared lab keys and a simulated spending allowance. Approval records a decision and never purchases equipment. The notification appears in the audit panel. Production use would require individual identities, managed secrets, durable notification retries and broader evaluation.
