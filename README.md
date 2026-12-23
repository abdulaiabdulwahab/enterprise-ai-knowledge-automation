# Enterprise AI Knowledge Assistant & Workflow Automation

An employee asks whether a five-year-old laptop qualifies for replacement. The assistant cites section 3.2, checks the assigned device, and prepares a request. The employee confirms it. A manager decides whether to approve it. Each step leaves evidence in SQLite.

[Build the project in eight guided sessions](TUTORIAL.md) · [Inspect the controls](core.py) · [Review the tests](test_desk.py)

```mermaid
flowchart TD
    UI[Streamlit] --> API[FastAPI and role checks]
    API --> G[LangGraph in Azure mode]
    G --> K[Knowledge agent]
    K --> V[Chroma policy search]
    V --> A[Azure OpenAI and LangChain]
    G --> B[Automation agent]
    B --> M[MCP tools]
    M --> D[(SQLite drafts)]
    API --> C[Employee confirmation]
    C --> D
    C --> N[n8n webhook]
    N --> H[Manager notification]
    H --> API
    API --> R[Manager decision]
    R --> D
    A --> U[Usage ledger]
    U --> D
```

## Quick start

From the repository root with Python 3.12 and Docker Compose, run these commands once for a fresh lab.

```bash
python setup_lab.py
docker compose up --build -d api ui
docker compose exec api python -m pytest -q
```

Visit [Employee desk](http://localhost:8501) and privately paste the ALICE value from .env. Try **What is the company's laptop replacement policy?** Then **My laptop is five years old. Submit a replacement request.** Confirm under Requests. Switch to MANAGER to approve. Run `docker compose down` when finished.

## What this demonstrates

| Engineering decision | Business reason | Evidence |
|---|---|---|
| Quote validation with source metadata | Reviewers can verify the answer against a policy | [Retrieval](cloud.py) |
| Separate draft, confirmation and approval | A model cannot authorize spending | [State transitions](core.py) |
| Server-assigned identity and scoped tools | Employees cannot select a coworker's record | [API](api.py) and [MCP](server.py) |
| Estimate before calling, record actual tokens afterward | Managers can compare consumption against a simulated allowance | [Usage](cloud.py) |
| Record delivery separately from approval | A notification outage does not erase a request | [Tests](test_desk.py) |

Local mode runs keyword lookup and real MCP tools without a model. Azure mode adds semantic retrieval and structured passage selection. Both use deterministic action routing. n8n is configured separately. The browser displays six exchanges, each question is processed independently.

This is a single-machine portfolio lab using fictional data. Shared role keys, local storage, simple language rules and estimated budgets limit its use. A production rollout would need per-person identity, durable delivery retries, monitoring, stronger evaluation and managed secrets. The CI workflow tests and builds without deploying.
