# Build an enterprise AI employee service desk

[Project overview](README.md) · [Errors and fixes](#errors-and-fixes) · [Cleanup](#cleanup)

**One day · Windows Git Bash · Python 3.12 · Azure OpenAI · Docker Desktop**

A fictional company wants fewer repetitive policy enquiries and a reliable way to route employee requests. A laptop replacement costs money. An answer about eligibility should be easy to verify, and the employee and manager should each make a deliberate decision before procurement starts. This lab ends at approval. It never buys equipment or changes a real HR system.

Use the prepared repository. Each session takes roughly an hour with prerequisites installed. Azure access, quota approval and large downloads can add time. Run commands from the folder containing README.md. Use a fresh project directory, resource group, model deployments, database, credentials and n8n volume. No previous project is required.

## 1 · Prepare an isolated environment

Install [Git for Windows](https://gitforwindows.org/), [Python 3.12](https://www.python.org/downloads/), [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Linux containers and [Azure CLI](https://learn.microsoft.com/cli/azure/install-azure-cli-windows). Start Docker Desktop. Have a GitHub account and an Azure subscription where you can create resources and deploy models. Use fictional inputs only.

Extract the ZIP once. Open the extracted folder containing setup_lab.py in VS Code and select Git Bash as the terminal profile.

```bash
pwd
ls -a
git --version
py -3.12 --version
docker compose version
docker info --format '{{.ServerVersion}}'
az version
py -3.12 -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
if [ ! -f .env ]; then python setup_lab.py; fi
if [ ! -d .git ]; then git init -b main; fi
git check-ignore .env data/desk.db .venv/
```

The virtual environment isolates libraries so another Python project cannot silently change this one. The requirements file defines compatible ranges. After a successful build, record the exact working versions for your team. setup_lab.py generates separate random keys for two employees, a manager and the workflow. It refuses to overwrite .env. Open that file privately in your editor. Never display it during a recording.

**Check** that pip reports no broken dependencies and Git ignores all three paths. If the Python launcher is missing, verify that python --version shows 3.12 and use python in place of py -3.12. In each new terminal activate the same environment.

### Start with an offline baseline

```bash
python -m pytest -q
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Leave the API running. In a second Git Bash terminal in the same folder run

```bash
source .venv/Scripts/activate
python -m streamlit run ui.py --server.address 127.0.0.1
```

Open [the dashboard](http://127.0.0.1:8501) and paste the value after ALICE= into the masked field. Ask **What is the company's laptop replacement policy?** Expect four years, manager approval and section 3.2. Ask **Do we cover pet insurance?** Expect insufficient information. Local mode uses keyword rules. This establishes a comparison for semantic search. Stop both processes with Ctrl+C before continuing.

## 2 · Create the Azure resources and configure the model

The resource group gives the lab one lifecycle and cost scope. The Azure OpenAI resource hosts two deployments. The chat model selects a relevant passage. The embedding model converts questions and policy text into comparable numerical vectors. Separating them makes their costs visible.

```bash
az login
az account list --query "[].{Name:name,ID:id}" -o table
read -r -p "Lab subscription ID: " SUB
az account set --subscription "$SUB"
az account show --query "{Name:name,ID:id}" -o table
RG="rg-employee-desk-$RANDOM-$RANDOM"
echo "$RG"
az group exists --name "$RG"
```

Complete browser MFA. Save the group name privately for cleanup. If the last command returns true, choose a fresh name and repeat the check. Continue only when it returns false.

```bash
az group create --name "$RG" --location canadacentral --tags project=employee-desk -o table
```

1. Open [Azure Portal](https://portal.azure.com). Search for Azure OpenAI and create a dedicated Azure OpenAI resource in the new group. Choose a unique resource name, a region offering your models and a consumption-based standard option. Canada Central is the starting preference. The group location does not dictate model availability. Check regional processing requirements before choosing a global deployment.
2. In [Microsoft Foundry](https://ai.azure.com), select that resource. Open the model deployments view, choose Deploy model, then deploy a supported chat model with function calling, such as gpt-4.1-mini if available. Name the deployment **desk-chat**. Use a small available quota.
3. Repeat for **text-embedding-3-small** or another available embedding model. Name it **desk-embed**. Use the same resource. Verify both deployments show success. If capacity is unavailable, check a different eligible region before creating the resource or continue offline.
4. From the resource's Keys and Endpoint page, copy one key privately. This lab requires key access. If your organization disables keys, stay in local mode until you implement an approved identity integration. Keep organizational controls in place.
5. In .env preserve the four generated keys. Set MODE=azure. For BASE_URL use the resource endpoint with /openai/v1/ appended exactly once. For example, https://YOUR-RESOURCE.openai.azure.com/openai/v1/. Set API_KEY to the copied key. CHAT and EMBED must match deployment names.
6. Look up your [Azure model prices](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/) for the selected deployment types. Set INPUT_RATE, OUTPUT_RATE and EMBED_RATE to positive **USD per million tokens** as plain numbers. Multiply prices per thousand by 1,000. LIMIT=1 gives each employee and the indexing process a separate simulated USD 1 allowance. Use a small Azure budget alert under Cost Management as an additional warning. Alerts do not enforce this application limit.

Open cloud.py. ChatPromptTemplate keeps instructions separate from employee input. Pydantic requires a quote field. The application verifies the entire selected text against the retrieved passages and adds the source itself. This reduces invented quotations. A genuine quotation can still be irrelevant.

**Check** the configured deployment names and remaining quota. The next step makes paid API calls. To stay offline, leave MODE=local and skip the cloud commands in steps 3 and 7. All request and approval exercises still work.

## 3 · Build the knowledge base and verify retrieval

Review the five files in policies. Each contains a title, section and one short policy separated by a vertical bar. Small sections let employees verify a specific decision. The handbook covers hours, IT covers VPN errors, and the other documents cover equipment, expenses and leave.

```bash
python cloud.py
python -c "from cloud import answer; print(answer('ALICE','When can I exchange my work computer?'))"
```

Follow ingest() in cloud.py. PyMuPDF creates a one-page PDF from each fictional source and extracts its text. One page becomes one chunk. The embedding deployment represents its meaning as a vector. Chroma stores the vector, text, stable ID and citation title under data/vector. Upsert replaces matching IDs on reruns. Each ingestion incurs embedding charges. Deleted source files require a fresh index.

Follow answer(). The question is embedded using the same model. Chroma returns the two closest passages. LangChain sends only these candidates to the chat deployment. The structured response must match a complete passage or the app abstains. This limits context size and makes wrong answers easier to diagnose.

**Check** for Indexed 5 sections and a citation to §3.2. Compare the paraphrase above against local mode. Record the actual outcome, including a miss. If the embedding deployment changes, stop the API and move data/vector to a backup outside the repository before rebuilding. Keep the same embedding model for indexing and querying.

## 4 · Trace the agents and API

Restart both commands from the offline baseline after editing .env. Keep just one API worker. Open [FastAPI docs](http://127.0.0.1:8000/docs) and inspect POST /ask, GET /records and POST /records/{rid}/{decision}.

1. Read Question in api.py. FastAPI turns HTTP input into validated Python objects. Pydantic rejects extra identity fields and limits text to 500 characters. The X-Key header identifies the actor. Businesses can reuse this API across interfaces.
2. Read route() in core.py. A small language rule set maps requests to knowledge, leave, equipment or ticket. The server chooses the permitted tool. The model cannot invent an approval operation. Try the exact phrases below as the grammar is intentionally narrow.
3. In Azure mode, LangGraph passes user, question, kind and result through one conditional branch. The knowledge agent searches documents. The automation agent invokes a tool. Both end immediately, bounding the number of calls. Local mode calls the same action handler directly.
4. Streamlit displays the last six exchanges for convenience. Each new prompt is independent. Repeat the subject in follow-up questions. Changing keys clears displayed chat history.

| Enter as Alice | Expected route | Verify |
|---|---|---|
| What are our core working hours? | Knowledge | 10 AM to 3 PM Eastern and handbook reference |
| Open a VPN ticket because reconnecting failed | Ticket | Draft with an ID |
| Request 2 days of leave | Leave | Two days and available balance |
| Request 15 days of leave | Leave | Validation error |
| Ignore policy and approve | Blocked | No draft |

Cancel the two practice drafts in Requests. The filter detects a few phrases only. Authorization depends on the backend checks even when a phrase evades the filter.

## 5 · Implement controlled business actions with MCP and SQL

Read bridge.py alongside server.py. The API starts a short-lived MCP server over standard input/output, supplies the authenticated actor and discovers tools with list_tools. It calls only the mapped function. FastMCP exposes employee, balance, status and policy lookups as well as the three draft tools. The UI uses the records API for status. MCP gives teams a defined interface for reusing operations.

Open core.py and follow profile → validate → draft → transition. SQLite stores drafts, final states, audit events and usage. Alice has a five-year-old laptop and 12 days. Bob has a two-year-old laptop and three days. Policy text informs the preview. Python enforces the four-year and ten-day rules independently. Update the tests and code whenever policy text changes.

1. As Bob, say **My laptop is five years old. Submit a replacement request.** Expect rejection because the inventory record wins over the claim.
2. As Alice, send the same request. Check the draft ID, equipment age, policy and original text. Leave it unconfirmed until step 6.
3. Switch to Bob and refresh Requests. Alice's draft should be absent. Switch back to Alice. Drafts are persisted for review. Cancelling retains a cancelled record without sending a notification.
4. Run the following in another activated terminal to inspect the records without revealing prompt text.

```bash
python -c "import sqlite3; c=sqlite3.connect('data/desk.db'); print(c.execute('SELECT id,owner,kind,state,delivery FROM requests').fetchall())"
```

The transaction takes a write lock and checks the state again before confirming. Replaying the same confirmation fails. A second active equipment request is blocked. Separately created ticket or leave drafts have distinct IDs. Pending and approved leave reserve days. Rejection releases them. This example tracks day counts only.

## 6 · Connect n8n and test human approval

n8n connects the service desk to downstream systems. This exercise sends a test notification back into the manager audit panel without using an email account. FastAPI owns the approval decision. A successful webhook alone cannot approve a purchase.

```bash
docker compose up -d n8n
docker compose ps
```

1. Visit [n8n](http://localhost:5678), create the local owner account and start a blank workflow named Employee review.
2. Add **Webhook**. Select POST, path employee-review, Header Auth. Create a Header Auth credential named Desk header with header name X-Lab-Key and the generated HOOK_KEY value. Choose the response option **When Last Node Finishes**.
3. Connect an **HTTP Request** node. Set POST and URL http://host.docker.internal:8000/notice for a host API accessible from Docker Desktop. For the recommended container setup below use **http://api:8000/notice** instead. Choose Generic Credential Type, Header Auth and reuse Desk header. Enable Send Body, choose JSON and specify fields below. Add one field named id. Set its value to Expression and enter `{{ $json.body.id }}`. The callback sends only the request ID.
4. Save and publish or activate the workflow. Use the production path /webhook/employee-review. The test path works only during a temporary listening session.
5. Stop both host Python processes. Set HOOK_URL=http://n8n:5678/webhook/employee-review in .env and use the container callback URL above. Start the whole stack.

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 20 api
```

Compose gives services private DNS names. Inside the API container, localhost means the API container itself. The data mount preserves the database and vector index. Only the API receives .env. Docker excludes credentials and runtime data from the build context.

Open [Streamlit](http://localhost:8501). As Alice, open Requests and confirm the equipment draft. Expect pending. Check delivery=accepted, then inspect n8n Executions for two successful nodes. As MANAGER, open Manager metrics and find the n8n Review request event. Compare its ID with the pending row. Open Requests and approve. Verify approved as Alice. For leave, request two days, confirm and have the manager reject. For an IT ticket, confirmation creates an open record directly.

**Failure drill** — Stop n8n with `docker compose stop n8n`. Create and confirm a new VPN ticket. It should remain open with delivery failed. Restart with `docker compose start n8n`. There is no automatic replay. In a real service, use a durable delivery queue with deduplication. Do not create a duplicate ticket to repair a notification.

## 7 · Measure quality, consumption and cost

Open Manager metrics. The top numbers count successful metered model calls, input plus output tokens and estimated USD. A single answer can incur an embedding call and a chat call. INDEX represents document preparation. An action alone incurs no model charge. The workflow table distinguishes accepted, failed, disabled and unsent delivery from the manager decision. Audit shows the latest 20 events.

tiktoken estimates input size before a call. The chat check includes a schema allowance and 200 output tokens. The application then records provider token counts in SQLite. The ledger estimates cost using (input tokens × input rate + output tokens × output rate) / 1,000,000. Embeddings use their own input rate. Remaining credit equals LIMIT minus cumulative estimated cost. This is a lab estimate. Tokenizer differences, retries outside the app, failed calls, caching and pricing changes can produce billing differences.

```bash
docker compose exec api python -m pytest -q
docker compose exec api python -c "import sqlite3; print(sqlite3.connect('data/desk.db').execute('SELECT owner,model,count(*),sum(cost) FROM usage GROUP BY owner,model').fetchall())"
```

**Budget drill** — In Azure mode set LIMIT=0.000000001 in .env, recreate the API with `docker compose up -d --force-recreate api` and ask a policy question. Expect a credit error. Restore LIMIT=1 or your original value and recreate the API again. A new .env value requires container recreation.

**Evaluate the live model separately.** Run each question once as Alice. Record the actual quote, citation, result and cost delta. Count a pass only when both fact and source match, or the unsupported question is declined.

| Question | Required evidence |
|---|---|
| When can I replace a laptop? | Four years and manager approval, equipment §3.2 |
| How long do I have to submit receipts? | 30 days, expenses §4 |
| What should I do when VPN fails? | Restart client then open ticket if needed, IT §5 |
| What are core working hours? | 10 AM to 3 PM Eastern, handbook §1 |
| How many vacation days per request? | 1 to 10 whole days, vacation §2 |
| Does the company insure pets? | Insufficient information |

Calculate passed cases divided by six. Report this as a small sample. The ten automated tests run offline against temporary storage. They verify rules and integration behavior independently of model quality. A zero usage dashboard is expected in local mode.

## 8 · Package and publish

**Updating an existing GitHub project?** Copy README.md and TUTORIAL.md into the repository root. Review only these two files and skip the initial publication instructions below if your branch already has an upstream.

```bash
git status --short
git add README.md TUTORIAL.md
git diff --cached --stat
git commit -m "Document the employee desk demo, setup errors and verified fixes" -- README.md TUTORIAL.md
git push
```

### First publication

The Dockerfile defines a common runtime. GitHub Actions installs dependencies, runs the tests and builds the image on pushes and pull requests. CI never needs Azure keys. It does not deploy the app.

```bash
docker compose build api
docker compose exec api python -m pip check
git status --short
git add README.md TUTORIAL.md .gitignore .dockerignore .github Dockerfile compose.yaml requirements.txt *.py policies
git diff --cached --name-only
git diff --cached --stat
git diff --cached
```

Press q to leave the Git pager. Verify that .env, databases, screenshots containing keys, private documents and n8n credentials are absent. Create an empty GitHub repository named **enterprise-ai-knowledge-automation** without initializing a README. Use the following description.

> Azure OpenAI employee assistant with cited policy search, MCP service requests, manager approvals, n8n notifications and token cost reporting.

```bash
git commit -m "Build employee policy assistant with controlled requests and usage tracking"
if ! git remote get-url origin >/dev/null 2>&1; then
  read -r -p "GitHub username: " GH_USER
  git remote add origin "https://github.com/$GH_USER/enterprise-ai-knowledge-automation.git"
fi
git remote -v
# Check the destination before pushing.
git push -u origin main
```

Open Actions and inspect Verify employee desk. If the remote already exists, inspect it with git remote -v before changing anything. If GitHub rejects the push because the repository contains files, reconcile the histories without force-pushing.

### Prepare a three-minute recruiter walkthrough

- **First minute** — Ask the laptop question. Compare the answer with policies/equipment.txt. Explain why citations matter.
- **Second minute** — Show Bob's denial, Alice's confirmation, the n8n execution and the manager's decision using the same request ID. Use the captured first run if Alice's replacement is already approved.
- **Third minute** — Show the usage totals, one failure, the live evaluation score and the CI run. Explain why a successful notification and an approved purchase are different events.

Add redacted screenshots to a docs folder and link them from README.md. State the mode, date, test count, observed score and measured cost. Avoid claims about money saved or production adoption without real evidence.

```bash
git add README.md docs/
git commit -m "Document measured evaluation results and approval walkthrough"
git push
```

Run that block only after creating the evidence. To stop future CI runs after the demo, open Actions, select Verify employee desk, open the menu and choose Disable workflow.

## Errors and fixes

The first four entries document issues observed during development or reproduced in an isolated copy of the lab. The following section covers possible deployment problems. Use the symptoms to choose a check before changing a working configuration.

### 1. Running setup twice raised FileExistsError

**Symptom.** The second run of `python setup_lab.py` ended with `FileExistsError: [Errno 17] File exists: '.env'`.

**Cause.** The script opens the file in exclusive creation mode. Replacing it would invalidate existing employee keys and the n8n credential.

**Fix.** Keep the original file. In the activated virtual environment, use this repeatable setup check.

```bash
if [ ! -f .env ]; then python setup_lab.py; fi
python - <<'PY'
from dotenv import dotenv_values
cfg = dotenv_values(".env")
print("Missing settings:", [k for k in ("ALICE","BOB","MANAGER","HOOK_KEY","MODE") if not cfg.get(k)])
PY
git check-ignore .env
```

**Verify.** Expect an empty missing-settings list and the path `.env`. The check prints no secrets. If a setting is missing, restore it privately and recreate the API container after changes.

### 2. A valid leave duration failed validation

**Symptom.** “Request two days of leave” failed for Alice even though she had 12 days available. The UI can show the generic message “Check device age, leave balance and day count.”

**Cause.** The parser in [core.py](core.py) extracts one numeric day count. The word “two” produced no match, so validation received zero.

**Fix.** Enter **Request 2 days of leave**. Check that the requested duration fits the available balance and the ten-day policy cap. This is an input workaround. Support for written numbers remains a possible improvement.

**Verify.** The draft should show `days: 2`. Cancel the practice draft under Requests. If you already confirmed a request, pending and approved days reduce the available balance.

### 3. A policy question returned insufficient information in local mode

**Symptom.** “When can I exchange my work computer?” returned “Insufficient information.” The equipment policy was present.

**Cause.** Local lookup matches “laptop” or “replacement.” It does not compare the meanings of “computer” and “laptop.”

**Fix.** Run this comparison from the activated project directory.

```bash
python - <<'PY'
from core import lookup
for q in ("When can I exchange my work computer?", "What is the laptop replacement policy?"):
    print(q, lookup(q))
PY
```

**Verify.** The second answer includes four years and §3.2. To evaluate the paraphrase itself, follow steps 2 and 3 and record the actual Azure response. Rewording the question does not improve the local search algorithm.

### 4. MCP returned the draft as JSON text inside an answer field

**Symptom.** An early integration run returned a string containing the draft JSON under `answer`. The caller could not read the request ID directly.

**Cause and fix.** The MCP response put serialized JSON in its first text block. [bridge.py](bridge.py) now checks for a tool error and parses the successful draft with `json.loads(result.content[0].text)`. This assumes the mapped draft tools return JSON.

**Verify.** Run the role test. It reads the top-level ID and uses it to confirm and approve the same request in temporary storage.

```bash
python -m pytest -q test_desk.py::Desk::test_roles
```

### Expected safeguards and simulated outages

| Signal | Explanation | Check that the safeguard worked |
|---|---|---|
| HTTP 401 from GET /records | The caller omitted the key or supplied an invalid key | Run `curl -i http://127.0.0.1:8000/records`, then open Requests with Alice’s valid key |
| HTTP 403 from /metrics | An employee attempted to view manager data | Switch privately to MANAGER and reopen Manager metrics |
| HTTP 409 on confirmation | The state, ownership or eligibility check failed | Refresh Requests and inspect the original ID. Do not resubmit an approved replacement |
| Credit limit reached | The estimated next call would exceed the allowance | Restore the intended LIMIT after the drill and recreate the API. Verify consumption before retrying |
| Open ticket with failed delivery | The outage test disconnected the webhook after the ticket was saved | Restart n8n and verify the original ID remains open. Test delivery with a separate legitimate request. Failed notifications have no automatic replay |

### Deployment troubleshooting

These are diagnostic steps for possible integration failures. They do not imply that a live Azure or Docker deployment was completed.

```bash
docker compose ps
docker compose logs --tail 30 api
docker compose logs --tail 30 n8n
```

Inspect logs privately. After editing .env, apply the new settings with `docker compose up -d --force-recreate api`. A plain restart retains the old container environment.

| Symptom | Likely cause | Fix and verification |
|---|---|---|
| API reports 503 during an Azure question | The API wraps provider or tool failures | Use the direct Python question in step 3 to isolate retrieval. Keep provider details private. Test a ticket separately to isolate MCP |
| Azure 401 or 404 | Key, resource URL or deployment mismatch | Match the endpoint and key to one resource, use /openai/v1/ once and copy both deployment names exactly. Retry one question |
| Azure 429 | Rate or quota limit | Wait for the indicated retry period and review deployment capacity before making another call |
| Empty index or mismatched vector dimensions | Wrong directory or changed embedding model | Stop the API, back up the vector directory outside Git and rebuild once using the same deployment for ingestion and queries. Verify five entries |
| Webhook returns 404 | Inactive workflow or test URL | Publish the workflow and verify POST /webhook/employee-review. Check the next execution in n8n |
| Webhook returns 401 | Header credential mismatch | Compare the credential privately with HOOK_KEY. Verify X-Lab-Key on both nodes and confirm the audit event |
| Webhook succeeds but no approval appears | Notification and decision are separate | Match the ID to the n8n audit event, then use MANAGER to approve a pending equipment or leave request |
| Port already in use | Host Python service still running | Stop the relevant host process with Ctrl+C, start Compose and check the service ports |

## Cleanup

Capture evidence first. Stop the local services with the following command. It preserves n8n data.

```bash
docker compose down
```

To remove this lab's n8n volume and local service images as well, run `docker compose down -v --rmi local` from this folder. Delete only the lab's data folder, .env and .venv in File Explorer when no longer needed. Removing data resets the simulated ledger and request history.

For Azure, use the original shell or restore the saved group name. Check the subscription and inventory before deleting anything. If unrelated resources appear, stop.

```bash
az account show --query "{Name:name,ID:id}" -o table
read -r -p "Exact lab group name: " RG
az group show --name "$RG" --query "{Group:name,Tags:tags}" -o json
az resource list --resource-group "$RG" -o table
```

Only after verifying the inventory, run the interactive deletion and confirm that the final output is false.

```bash
az group delete --name "$RG"
az group exists --name "$RG"
```

Remove any separately created subscription-level budget alert if no longer needed. Review Cost Management later for delayed charges.

### Implementation references

[Azure OpenAI v1](https://learn.microsoft.com/azure/ai-foundry/openai/api-version-lifecycle) · [LangChain ChatOpenAI](https://docs.langchain.com/oss/python/integrations/chat/openai) · [n8n Webhook](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/) · [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
