# Phase 3 • From a scan to a manager decision

An employee submits a single scanned invoice or receipt. Finance gets a traceable request with structured fields, exceptions and a linkable blob identifier. This portfolio lab makes no payment. Measure review rate, duplicate frequency and observed extraction errors before claiming savings.

## Start on a feature branch

In a clean existing clone, keep the supplied patch outside the repository. Run from Git Bash. Skip patch application if already using the full updated source.

```bash
git status --short
git switch main
git pull --ff-only origin main
git switch -c feature/phase-3-document-processing
git apply --check "$HOME/Downloads/phase3.patch" && git apply "$HOME/Downloads/phase3.patch"
code .
```

If the check fails compare your checkout to cb4189a and reconcile any changed files in VS Code. Never overwrite local work. For a new folder without Git metadata, clone the original repository first to retain its history.

## Local demonstration

Use Python 3.12 in Windows Git Bash. Keep the original four lab keys private. Existing installations can add DOC_MODE=demo to .env. Disable HOOK_URL during isolated tests. Use a new LAB_DATA directory only if you also generate fixtures in that directory.

```bash
py -3.12 -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip check
if [ ! -f .env ]; then python setup_lab.py; fi
python samples.py
python -m unittest -v
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

In a second Git Bash terminal in the repository run

```bash
source .venv/Scripts/activate
python -m streamlit run ui.py --server.address 127.0.0.1
```

Open http://127.0.0.1:8501. Use ALICE's key, then Documents. Submit data/samples/invoice.png, repeat for HTTP 409, then submit rescan.png to flag a changed image with the same invoice number. Check receipt.png, late.png (31 days), mismatch.png (119 vs 113), uncertain.png (simulated low confidence). Use BOB to check isolation. Use MANAGER in Requests to approve or reject. Verify the final state as ALICE. Demo matches generated image hashes to mock fields and performs no OCR. Generate samples again if stale. Existing records remain.

```mermaid
flowchart TD
  U[Streamlit] --> A[FastAPI employee check]
  A --> D{Known hash?}
  D -->|Yes| X[409]
  D -->|No, cloud| R[Azure Read OCR]
  R --> C{English labels}
  C -->|Invoice or receipt| P[Prebuilt extraction]
  C -->|Unclear| H[Flag unknown]
  P --> B[Private Blob]
  H --> B
  B --> V[Pydantic and expense rules]
  D -->|No, demo| F[Fixture lookup]
  F --> V
  V --> Q[SQLite pending request]
  Q --> N[Optional n8n notification]
  Q --> M[Manager decision]
```

## Azure from scratch

Use a subscription where you may register providers, create resources and assign roles. S0 analysis and storage are billable. Review budget and region before running. Use only synthetic scans.

```bash
az login
az account list -o table
az account set --subscription "YOUR-SUBSCRIPTION-ID"
az account show -o table
bash provision.sh
source data/azure.env
az resource list -g "$RG" -o table
```

The script persists generated names under ignored data, registers Storage and Cognitive Services, creates a tagged Canada Central group, StorageV2 LRS account and Document Intelligence S0 custom endpoint. It grants your CLI user Storage Blob Data Contributor and Cognitive Services User on their respective resources and retries private container creation. It does not edit credentials. Copy its three output settings into .env once. Use MODE=local for chat until optional model setup in [the foundation tutorial](TUTORIAL.md) sections 2–3. Use the new group for those resources. Restart host Uvicorn after edits. Host Azure CLI credentials are not inherited by Docker. For an Azure-hosted API grant the same data roles to its managed identity.

Submit a generated scan under DOC_MODE=azure. Verify source azure, actual extracted fields and the corresponding blob name. Review flagged originals in Azure Portal under the storage account, Containers, scans, using an authorized identity. Reviewers need separate storage access. Demo confidence values do not influence Azure. The API calls prebuilt-read then prebuilt-invoice or prebuilt-receipt when classified. Two analyses can incur charges per page. These costs are outside chat token metrics.

```bash
az storage blob list --account-name "$STORE" --container-name scans --auth-mode login --query "[].name" -o tsv
docker compose up -d n8n
```

Follow [section 6](TUTORIAL.md) for Header Auth, using http://host.docker.internal:8000/notice for the Docker Desktop callback to the host and HOOK_URL=http://127.0.0.1:5678/webhook/employee-review for host API delivery. Verify the host is reachable from Docker Desktop. Keep the API private. Only id, kind and state are sent in the body. Look for the n8n audit event before a decision. A failed delivery leaves a pending request. No automatic retry.

## Limits and recovery

- 401 means check the lab key. 403 on upload means the manager account is review-only. 415 means check file signature. 422 means check demo fixtures or use one unlocked page. 413 means reduce to 4 MiB.
- Azure 403 during provisioning warrants checking subscription, role assignments and propagation. Rerun bash provision.sh with the same data/azure.env. For API 503 check Manager metrics audit exception type, CLI login, endpoint, network and quota. After timeouts check Requests before resubmission.
- Receipt age uses Toronto dates and policies/expenses.txt. Missing or uncertain fields, unsupported currency, future dates, mismatches and possible duplicates are review flags. 85% and CAD are lab choices. Tips and discounts need manual reconciliation. The matching rule is vendor plus invoice ID or merchant plus date and total. Similar transactions can be legitimate.
- SQLite enforces exact uniqueness per mode. Concurrent duplicates can still incur OCR charges. A storage write followed by database failure may leave an orphan. Keep the database and blob store together. Real deployment needs enterprise authentication, malware scanning, ingress limits, encrypted records, retention controls, durable jobs and monitored retries.

## Publish and remove lab resources

```bash
git status --short
git add README.md PHASE3.md .env.example api.py core.py documents.py samples.py ui.py setup_lab.py requirements.txt test_desk.py provision.sh
git diff --cached --check
git diff --cached --stat
git commit -m "Add document intake, expense checks and manager review"
git push -u origin feature/phase-3-document-processing
```

Open a pull request into main. Review CI tests and Docker build. Provide redacted screenshots of the review flags and manager decision. Report live OCR results only after verifying them.

Stop host terminals with Ctrl+C. Stop n8n if started. Verify the subscription, tag and complete resource list before confirming group deletion. Preserve any shared resources and prior data. Keep the names file until deletion is verified.

```bash
docker compose stop n8n
source data/azure.env
az account show -o table
az group show --subscription "$SUB" -n "$RG" --query "{id:id,tags:tags}"
az resource list --subscription "$SUB" -g "$RG" -o table
az group delete --subscription "$SUB" -n "$RG"
az group exists --subscription "$SUB" -n "$RG"
```

Return DOC_MODE to demo and MODE to local. Clear cloud credentials and HOOK_URL. Remove only disposable samples. Do not delete the shared database or Docker volumes if keeping prior work.
