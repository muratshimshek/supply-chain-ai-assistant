# Supply Chain AI Assistant

The Supply Chain AI Assistant helps warehouse teams manage industrial spare parts inventory and plan replenishment. In this local educational project, the assistant retrieves inventory, explains policy and starts reports. Python calculates quantities, Temporal tracks decisions, and an authorized manager reviews each report. No purchase orders are placed.

[v1.0.0 release notes](CHANGELOG.md) · [Getting started](#getting-started) · [Validation](#validation) · [Testing](#testing)

## Application Screenshots

<img src="docs/screenshots/login.webp" width="880" alt="Supply Chain AI Assistant sign-in page with empty username and password fields">

**Sign in.** The dashboard uses the signed-in user's role and warehouse assignments to determine which reports they can access.

<details>
<summary>Explore the assistant, report review and workflow history</summary>

<img src="docs/screenshots/ai-assistant.webp" width="820" alt="Assistant workspace with the country manager profile and three suggested tasks">

**Assistant workspace.** A country manager can start a conversation about inventory, sales or stock policy. The sidebar shows the account's country and warehouse scope.

<img src="docs/screenshots/ai-chat-demo.webp" width="820" alt="English chat listing five industrial spare parts at TR-IST-001 and citing POL-004 for Electrical Connectors">

**Inventory and policy lookup.** The warehouse manager asks in English which parts are in stock. The assistant lists each SKU and quantity, then cites `inventory_policy.txt` for the 60-day coverage target for Electrical Connectors (PRD-004).

<img src="docs/screenshots/report-management.webp" width="820" alt="Reports panel with creation fields, tracking by ID, page filters and an approved Istanbul report">

**Report management.** Managers can request a report, track an existing ID and filter the current page by status. Each card identifies the creator, warehouse and sales period.

<img src="docs/screenshots/approved-report.webp" width="820" alt="Approved PDF for the Istanbul warehouse showing stock, sales, coverage targets and replenishment quantities for five industrial spare parts">

**Approved replenishment report.** The 30-day analysis recommends 40 Industrial Bearings, 460 Hydraulic Filters and 870 Electrical Connectors. The finalized PDF records the manager's decision and the policy behind each recommendation.

<img src="docs/screenshots/temporal-workflow.webp" width="820" alt="Earlier local Temporal execution showing the approval signal, approver validation, PDF finalization and email activity">

**Temporal workflow history.** This earlier local development run shows how the approval signal led to approver validation, PDF finalization and local email queuing. It is a separate execution from the final Docker validation.

</details>

## Why this exists

A warehouse manager needs to balance on-hand spare parts against recent demand and product-specific coverage targets. For example, hydraulic filters require 45 days of coverage, while electrical connectors require 60. A country manager needs to review the recommendation and identify the policy behind it. This project puts both tasks in one workspace, with a downloadable PDF and a local record of approved reports.

- Sign in, see assigned scope, and ask questions in natural language.
- Compare daily demand and coverage with validated SKU policies.
- Review accessible reports, track a specific ID, preview or download PDFs, and approve or reject pending requests.
- Inspect workflow history in Temporal UI and verify that the final PDF matches the local email attachment.

## Architecture

```mermaid
flowchart LR
    Browser["Vanilla JS dashboard"] -->|Bearer JWT| API[FastAPI]
    API --> SQL[(SQLite)]
    API --> Agent[Python agent]
    Agent -->|Converse| Nova[Bedrock Nova Lite]
    Agent -->|stdio| MCP[FastMCP subprocess]
    MCP -->|User-scoped HTTP| API
    MCP -->|Stock analysis| T[Temporal Server]
    API -->|Start, query, signal| T
    UI[Temporal UI] --> T
    T --> PG[(PostgreSQL history)]
    T --> ES[(Elasticsearch visibility)]
    W[Python worker] -->|Poll task queue| T
    W --> SQL
    W --> OS[(OpenSearch policies)]
    MCP -->|Policy search| OS
    MCP --> Titan[Bedrock Titan Embeddings]
    Index[Policy indexing script] --> Titan
    Index --> OS
    W --> PDF[(Report files)]
    API --> PDF
    W --> Mail[(Local EML outbox)]
```

| Component | Selection rationale |
| --- | --- |
| Python 3.13, FastAPI, SQLAlchemy, Alembic | Typed HTTP contracts and versioned relational schema, with one local SQLite file for the application. |
| HTML, CSS, JavaScript | Same-origin static UI with no frontend build or external scripts. |
| Argon2 and PyJWT | Password hashing and short-lived signed access tokens. |
| FastMCP and Bedrock | Discoverable tools and a managed model interface. The model selects tools and explains results. |
| OpenSearch 2.19.0 | Keyword matching for SKU rules and k-NN search over policy text share one index. |
| Temporal Server and admin tools 1.33.0, UI 2.58.1 | Durable child workflows, activity retries, timers, signals, and history replay. |
| PostgreSQL 16 and Elasticsearch 7.17.27 | Match the existing Temporal persistence and visibility setup. These stores are separate from application SQLite and policy OpenSearch. |
| ReportLab and Python email | Local PDFs and inspectable MIME attachments without an email provider. |

Direct Python dependencies are pinned in [requirements.txt](requirements.txt). The optional browser test adds [websockets](requirements-dev.txt). The deployment targets a private development machine.

## Request and approval lifecycle

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant T as StockReportWorkflow
    participant A as StockAnalysisWorkflow
    participant W as Activities
    actor Manager
    User->>API: POST /reports or chat tool
    API->>API: Check user and warehouse
    API->>T: Start workflow
    API->>API: Insert report metadata
    API-->>User: 202 and report ID
    T->>A: Start child analysis
    par Inventory
        A->>W: Authorize and fetch quantities
    and Sales
        A->>W: Authorize and aggregate sales
    end
    A->>W: Retrieve SKU rules, validate and calculate
    A-->>T: Product metrics and references
    T->>W: Write pending PDF
    alt Manager decision within 24 hours
        Manager->>API: POST approval with boolean
        API->>T: Signal after scope and state checks
        T->>W: Revalidate approver
    else Timeout
        T->>T: Select EXPIRED
    end
    T->>W: FINALIZING, replace PDF atomically
    alt Finalization fails
        T->>T: FINALIZATION_FAILED
    else Approved
        T->>W: Queue finalized attachment once
    else Rejected or expired
        T->>T: Complete without email
    end
```

**Agent and MCP.** The API retrieves the verified profile before inference. [agent_registry.json](agent_registry.json) selects active version `1.0.0` by default, with Amazon Nova Lite and six tools. `AGENT_VERSION` can select a supported active version. Version `1.1.0` is inactive. Discovery is filtered and each invocation is checked against the allowlist. Only inventory, sales, stock analysis, policy search, report creation and status are exposed. Approval is a separate human action. Each chat request starts a bounded loop of up to five model iterations. Chat history is displayed locally, and the endpoint receives one message per request.

**Retrieval and calculation.** [The policy document](documents/inventory_policy.txt) contains seven sections. Semantic questions use normalized 512-dimensional Titan vectors. Stock calculations use exact SKU matches and reject missing, duplicate or invalid rules. For a positive sales window, daily demand is sales divided by days. Target stock is `ceil(total_sales × target_days / sales_days)`. Additional quantity is `max(0, target_stock - quantity)`. Zero demand yields no coverage estimate. The model is instructed to use verified data. Model-generated prose still needs review.

**Access control.** Role checks (RBAC) combine with country and warehouse attributes (ABAC). Warehouse managers can read their own warehouse. Country managers can read and decide within their country. Global managers can read and decide across countries. Invalid scope combinations fail closed. The API checks requests and the worker rechecks activity permissions. The dashboard stores its JWT in memory, clears state on logout or expiry and downloads PDFs using authenticated requests. Markdown is rendered with DOM text nodes. Refreshing the browser requires signing in again.

**Durability and observability.** The worker polls `supply-chain-queue`. Most activities retry up to five attempts with exponential backoff. Approver validation allows three attempts. A signal acknowledgement does not guarantee acceptance. The workflow retains the first authorized decision. Finalization writes a temporary PDF and replaces the pending file. A hard link publishes at most one outbox file per report ID on a compatible local filesystem. Repeating report creation starts a new workflow. Request logs include route templates, request IDs, status and elapsed time. Agent logs include model version, usage and tool durations. Use the response `X-Request-ID` and workflow ID for diagnosis. Protect Temporal UI and histories as business data.

## Getting started

Run commands from the repository root. Examples use PowerShell. Use Python 3.13 (tested with 3.13.14), Docker with Linux containers and a recent Compose supporting inline configs and `up --wait`. Allocate enough memory for both search engines. Check their logs if the Docker host needs a higher `vm.max_map_count`. Initial setup needs network access for images and Python packages. Bedrock access is optional for the SKU-only report demo.

### Docker Compose

The full stack uses a separate Compose project, `supply-chain-local`. Generate a private configuration file once. The helper refuses to overwrite existing files. Keep the same configuration for subsequent starts.

```powershell
python -m scripts.setup_env --compose
docker compose --env-file .env.compose config --quiet
docker compose --env-file .env.compose up -d --build --wait --wait-timeout 180
docker compose --env-file .env.compose ps
docker compose --env-file .env.compose exec api python -m scripts.seed_db
docker compose --env-file .env.compose exec api python -m scripts.build_policy_index --sku-only
```

Open [the dashboard](http://127.0.0.1:8001/), [API docs](http://127.0.0.1:8001/docs) or [Temporal UI](http://127.0.0.1:8081/). Only the application and UI bind to host loopback. Containers reach each other by service name. Avoid running a second stack against the same ports. The API and worker share the SQLite, report and outbox volumes. Other volumes persist PostgreSQL, Elasticsearch and policy data. Schema setup, namespace registration and Alembic migration are one-shot jobs. API health checks HTTP liveness. Worker health checks task queue pollers. Dependency health does not prove Bedrock access or policy completeness.

```powershell
docker compose --env-file .env.compose logs --tail 50 worker api
docker compose --env-file .env.compose restart api worker
docker compose --env-file .env.compose stop
```

Use the same `up` command to resume. Never remove volumes to resolve a migration or replay error. Keep backups before upgrades. The standalone `docker-compose.opensearch.yml` is for host development only.

### Local Python development

Create a virtual environment. If you already have a private `.env`, skip the setup helper and compare variable names with [.env.example](.env.example). For Unix shells use `source .venv/bin/activate`.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.setup_env
python -m alembic upgrade head
python -m scripts.seed_db
docker compose -f docker-compose.opensearch.yml up -d
python -m scripts.build_policy_index --sku-only
```

Wait until OpenSearch responds on port 9201 before indexing. Use an existing local Temporal service with the default namespace at `localhost:7233`, or start a separate Temporal CLI dev server with `temporal server start-dev --db-filename temporal-dev.sqlite` on an unused port configuration. The full Compose stack keeps Temporal private. Run the worker and API in separate activated terminals at the repository root.

```powershell
python worker.py
```

```powershell
python -m uvicorn api:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open [the host dashboard](http://127.0.0.1:8000/). Run one compatible worker set per task queue. Avoid connecting unrelated application databases to the same queue.

### Configuration

| Setting | Meaning |
| --- | --- |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRATION_MINUTES` | Independent random signing key of at least 32 characters, HS256 only, 30 minutes by default. |
| `TEMPORAL_DB_PASSWORD` | Compose PostgreSQL password. Keep it consistent with the initialized volume. |
| `API_PORT`, `TEMPORAL_UI_PORT` | Compose host ports, default 8001 and 8081. |
| `DATABASE_URL` | Host default is project-root `warehouse.db`. Compose uses `sqlite:////app/data/warehouse.db`. |
| `API_BASE_URL`, `TEMPORAL_ADDRESS`, `OPENSEARCH_HOST`, `OPENSEARCH_PORT` | Local defaults in the example. Compose sets internal routes to `api:8000`, `temporal:7233` and `opensearch:9200`. |
| `TEMPORAL_TASK_QUEUE`, `AGENT_VERSION`, `LOG_LEVEL` | Worker routing, agent selection and application log verbosity. Use INFO for normal operation. |
| `AWS_DEFAULT_REGION`, `AWS_BEARER_TOKEN_BEDROCK` | Default region `eu-north-1`. Supply a private Bedrock credential with access to the configured models only when using chat or embeddings. |

Shell environment variables take precedence. Keep private files out of source control and screenshots. Avoid printing expanded Compose configuration. Restart with `up -d` after changing container environment settings. The Docker image excludes environment files. No AWS infrastructure is created.

### Database and policy safety

- The migration job runs `python -m alembic upgrade head`. Host users can also run `python -m scripts.init_db`. Check `python -m alembic current` first on an existing database. Back up the file while writers are stopped. A pre-Alembic database requires manual schema comparison before adoption. Do not blindly stamp it. Revision `61124ef8c0ac` backfills populated older sales rows with unique legacy references. Already upgraded databases do not rerun that revision.
- Seeding is explicit. Existing users, passwords and stock quantities are preserved. Enter a private password of at least 12 characters for each missing demo user. Repeating the same sales window skips existing references. The default fixture covers the 30 days before 2026-12-26. For a fresh current demo, replace the seed command with `python -m scripts.seed_db --reference-date (Get-Date -Format yyyy-MM-dd)` on the host, or append the same option to the Compose seed command. Changing windows adds rows. Avoid seeding operational or legacy data with overlapping sales. The live report window ends before today, so the default fixture can produce zero sales.
- SKU-only indexing reads the real policy text without AWS. Run `python -m scripts.build_policy_index` without the flag for semantic retrieval, or `docker compose --env-file .env.compose exec api python -m scripts.build_policy_index`. This can incur Bedrock charges. Stable policy IDs prevent duplicates. Matching documents are skipped and missing embeddings can be added. Changed source text or metadata stops indexing for review. The two `scripts.update_policy_*` utilities are explicit maintenance operations for legacy indexes.
- PDFs and messages remain local. Inspect them with `docker compose --env-file .env.compose exec api ls reports outbox`. A failed finalization can leave the pending PDF visible.

## Demo

The demo catalog uses one coverage policy per spare part.

| SKU | Spare part | Policy | Target coverage |
| --- | --- | --- | --- |
| PRD-001 | Industrial Bearings | POL-001 | 30 days |
| PRD-002 | Hydraulic Filters | POL-002 | 45 days |
| PRD-003 | Drive Belts | POL-003 | 30 days |
| PRD-004 | Electrical Connectors | POL-004 | 60 days |
| PRD-005 | Pressure Sensors | POL-005 | 15 days |

1. Sign in as `murat` (Istanbul). Without Bedrock, go directly to Reports. With Bedrock and semantic indexing configured, try these prompts in the assistant.
   - “List the industrial spare parts in my warehouse with their SKUs and quantities.”
   - “What is the target stock coverage for Electrical Connectors (PRD-004)? Cite the policy ID and source.”
2. Create a 30-day report for `TR-IST-001`. Save the ID. Observe processing and the pending PDF. Try accessing it as `ahmet` (Ankara) to see cross-warehouse denial.
3. Sign in as `mehmet` (Türkiye country manager) or `david` (global manager). Inspect the PDF and choose Approve or Reject. Confirm in the dialog. Watch for the final status and download the updated PDF.
4. An approved report produces one local `.eml` with the finalized attachment. A rejection or expiration does not send mail. See workflow events in Temporal UI. No external delivery takes place.

## Repository map

| Path | Responsibility |
| --- | --- |
| `api.py`, `static/` | HTTP routes, login, dashboard and report management |
| `agent*.py`, `agent_registry.json`, `server.py`, `api_client.py` | Agent loop, tool policy, MCP and user-scoped API access |
| `models.py`, `repositories.py`, `database.py`, `migrations/` | Persistence and migrations |
| `workflows.py`, `activities.py`, `worker.py`, `temporal_client.py` | Orchestration, side effects and worker startup |
| `documents/`, `policy_*.py`, `stock_analysis.py` | Policy retrieval, validation and arithmetic |
| `report_*.py`, `email_service.py` | PDF generation and local outbox |
| `scripts/`, `tests/` | Setup, maintenance, unit, integration and end-to-end checks |
| `Dockerfile`, `compose.yaml` | Full local deployment |

## Validation

### Industrial demo validation

The manual Docker walkthrough used live Amazon Bedrock Nova Lite inference and MCP inventory retrieval. The English conversation showed all five industrial spare parts at `TR-IST-001`. Temporal analyzed 30 days of sales and generated a report for human review. The approved PDF showed a total of **1,370 additional units across three SKUs**. The workflow queued the finalized attachment in the local email outbox without sending external mail.

Both the host and Docker OpenSearch indexes contained seven policies with valid 512-dimensional Titan embeddings. A live semantic query for Electrical Connectors (PRD-004) ranked POL-004 first in both environments and confirmed the 60-day coverage target.

### Automated coverage

Automated checks covered authentication, warehouse access, stock calculations, browser interactions, workflow retries, approval and expiration, PDF finalization, outbox attachments and replay. The Docker MCP test used real inventory retrieval with simulated model output. The browser test simulated inference and workflow responses.

The optional automated Bedrock inference, embedding and semantic retrieval tests were **not run** for v1.0.0. The live results above came from the manual walkthrough and separate index validation.

## Testing

Use the module commands below from the root. These are executable assertion scripts. Do not use Python optimization flags. Test outcomes describe only the services each test exercises.

```powershell
python -m tests.run
python -m tests.e2e.test_browser
python -m tests.integration.test_clock
python -m tests.integration.test_replay
```

- `tests.run` uses a temporary SQLite database, migrated from populated legacy sales through head. It exercises the unit scripts, constraints, authorization, seed idempotency, API login, scope, listing and error paths. It mocks Temporal and model interactions. Test passwords and signing keys are ephemeral.
- `test_browser` uses installed Chrome or Chromium, a new profile and a local test API. Set `CHROME_PATH` if needed. Login, JWT validation, HTTP, PDF creation and browser downloads are real. Workflow responses and model text are simulated. The test checks a Blob preview URL, not a pixel comparison of the viewer.
- `test_clock` starts the Temporal SDK's time-skipping test server. The SDK may download a CLI binary. It uses controlled activities, deliberately logs a transient error and a PDF failure, checks parallel retrieval, retry, expiration and delivery, and replays the resulting histories. No 24-hour sleep is required.
- `test_replay` reads completed stock-report histories from the configured Temporal namespace. Run it only where you have access. It requires at least one completed report and prints counts for legacy, unmarked and patched histories. It never signals workflows. An empty namespace cannot establish compatibility.

### Real service tests

Use a **separate, freshly seeded test deployment**, with the default fixed sales date and the default user insertion order. These tests start workflows, create reports and send decisions. They assume demo user IDs 1–3. Do not run them on a shared deployment. Stop any stack using the same ports first. Use a new project name and a new private test configuration for each independent deployment. Run the following from PowerShell with a private `.env.compose` already created.

```powershell
$project = "sc-test-" + [guid]::NewGuid().ToString("N").Substring(0,8)
function Invoke-TestStack { docker compose --env-file .env.compose -p $project @args }
Invoke-TestStack up -d --build --wait --wait-timeout 180
Invoke-TestStack exec api python -m scripts.seed_db
Invoke-TestStack exec api python -m scripts.build_policy_index --sku-only
Invoke-TestStack exec api python -m scripts.build_policy_index --sku-only
function Invoke-StackTest {
    param([string]$Module)
    Invoke-TestStack run --rm --no-deps -T -v "./tests:/app/tests:ro" -e DISPOSABLE_STACK=yes api python -m $Module
    if ($LASTEXITCODE -ne 0) { throw "Failed $Module" }
}
Invoke-StackTest tests.integration.test_temporal
Invoke-StackTest tests.integration.test_opensearch
Invoke-StackTest tests.integration.test_product_policy
Invoke-StackTest tests.integration.test_policy_stock_analysis
Invoke-StackTest tests.integration.test_report_generator
Invoke-StackTest tests.e2e.test_stock_workflow
Invoke-StackTest tests.e2e.test_workflow_authorization
Invoke-StackTest tests.e2e.test_report_approval
Invoke-StackTest tests.e2e.test_report_workflow
Invoke-StackTest tests.e2e.test_stack
Invoke-StackTest tests.integration.test_replay
Invoke-StackTest tests.e2e.test_storage
Invoke-TestStack restart api worker
Invoke-TestStack ps
# Wait for both application services to be healthy.
Invoke-StackTest tests.e2e.test_storage
Invoke-TestStack stop
```

The stack harness issues test tokens inside the disposable container and invokes the API client and report API scripts. It checks access denial, duplicate decisions, the updated email attachment and a real MCP inventory call with simulated Bedrock output. For interactive host checks use `python -m tests.integration.test_api_client` and `python -m tests.e2e.test_report_api` against an isolated host API with shared local report and outbox paths.

**Optional paid integration tests** require a configured Bedrock account. The semantic retrieval test also requires an embedded policy index. Run only with permission to incur charges.

```powershell
python -m tests.integration.test_bedrock
python -m tests.integration.test_embedding
python -m tests.integration.test_policy_retriever
```

## Known limitations

- SQLite suits a single local deployment. Concurrent writes, filesystem locking and multi-host scaling require further design. Do not share the SQLite volume across machines.
- Starting Temporal and inserting SQL metadata are separate writes. A failed insert can leave a workflow outside the listing. Manual lookup may still work using its ID. There is no reconciliation job or HTTP creation idempotency key.
- PDFs and outbox files depend on shared local storage. Historical PDFs created before finalization may still say pending. Approval and email delivery are separate states. The outbox is a local demonstration, with no SMTP, routing or delivery guarantees.
- Authentication uses local accounts and expiring tokens. There is no central revocation, refresh flow, SSO, MFA or login throttling. The local HTTP deployment provides no TLS. Temporal UI and search services assume a trusted machine and network. Keep their histories, local files, container environment and logs private.
- Report listing queries workflow status per row with concurrency limited to five per request. This cost grows with active sessions. Polling runs every ten seconds while Reports is open. The dashboard loads ten rows plus one lookahead. Filters apply only to the current page, and concurrent inserts can shift offset pagination. Lookup-only records may lack metadata.
- Workflow compatibility depends on recorded activity payloads and the `report-finalization-v1` patch marker. Missing `report_data` selects legacy behavior. Two earlier pre-marker worker build IDs identify histories without the approval timer or email command. Reports with `report_data` finalize whether or not a marker was recorded. Build IDs are specific to the observed histories. Retain these branches and replay representative histories before changing workflow commands. The SDK build-ID accessor is deprecated. This project has no managed worker rollout strategy.
- Chat and semantic search depend on model access, latency and cost. The agent prompt and tool rules cannot guarantee factual prose. Check source quantities and policies before acting. Direct dependency versions are pinned, but transitive dependencies and image digests are not locked.

## Future work

First add reconciliation for missing report records, a queryable status projection, global filtering, explicit request idempotency and a tested worker version rollout. Add CI with historical replay fixtures after reviewing histories for sensitive data.

A possible cloud migration would evaluate **Amazon Bedrock AgentCore** for agent hosting, **Amazon ECS or EKS** for API and worker deployment, **Amazon S3** for private PDFs, **managed relational databases** for application and workflow persistence, an **enterprise identity provider** for SSO and lifecycle management, **managed OpenSearch** for retrieval, and **production email delivery** with retries and delivery tracking. These are proposals. The current implementation runs locally and uses Bedrock runtime APIs only when configured.
