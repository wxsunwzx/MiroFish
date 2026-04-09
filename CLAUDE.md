# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MiroFish is a multi-agent swarm intelligence prediction engine. Users upload seed materials (news, reports, novels) and describe prediction requirements in natural language. The system constructs a parallel digital world where AI agents interact on simulated social platforms (Twitter-like + Reddit-like via CAMEL-AI OASIS), then generates prediction reports.

**Tech Stack:** Vue 3 + Vite (frontend) | Flask + Python 3.11-3.12 (backend) | CAMEL-AI OASIS v0.2.5 (simulation) | Zep Cloud or Graphiti + Neo4j (knowledge graph)

## Build & Development Commands

```bash
# Install all dependencies (Node + Python)
npm run setup:all

# Run full dev environment (frontend + backend concurrently)
npm run dev

# Run individually
npm run frontend    # Vite dev server at http://localhost:3000
npm run backend     # Flask server at http://localhost:5001

# Build frontend for production
npm run build

# Install Python deps only (uses uv package manager)
npm run setup:backend    # equivalent to: cd backend && uv sync

# Run backend directly
cd backend && uv run python run.py

# Docker (with Neo4j for local KG mode)
docker-compose -f docker-compose.local.yml up
```

No test suite is currently set up. pytest and pytest-asyncio are listed as optional dev dependencies in `backend/pyproject.toml`.

## Architecture

### 5-Step Workflow Pipeline

Each step maps to a frontend route and backend API endpoint:

| Step | Frontend Route | API Endpoint | Key Services |
|------|---------------|--------------|-------------|
| 1. Graph Building | `/process/:projectId` | `POST /api/graph/ontology/generate` | `OntologyGenerator`, `TextProcessor` |
| 2. Environment Setup | `/process/:projectId` | `POST /api/graph/build` (async) | `GraphBuilderService`, `OasisProfileGenerator` |
| 3. Simulation | `/simulation/:simId/start` | `POST /api/simulation/start` | `SimulationRunner`, `SimulationManager` |
| 4. Report Generation | `/report/:reportId` | `POST /api/report/generate` (async) | `ReportAgent` |
| 5. Deep Interaction | `/interaction/:reportId` | `POST /api/report/chat` | `ReportAgent` |

### Backend (`backend/`)

- **App factory:** `backend/app/__init__.py` — `create_app()`, suppresses `multiprocessing resource_tracker` warnings before imports (required by OASIS/transformers), sets `ensure_ascii=False` globally for Chinese JSON
- **3 Blueprints:** `graph_bp` (`/api/graph`), `simulation_bp` (`/api/simulation`), `report_bp` (`/api/report`)
- **Config:** `backend/app/config.py` — loads `.env` from project root (two levels up from `config.py`)

**Async pattern — no Celery, no WebSockets.** All background work uses `threading.Thread(daemon=True)`. Progress tracking is polling-based:
- `TaskManager` (singleton) persists task state to `backend/uploads/tasks/<task_id>.json`
- Frontend polls `GET /api/graph/task/<task_id>`, `GET /api/report/<id>/sections`, `GET /api/simulation/run-state/<id>`
- On server restart, tasks are restored from disk JSON files

**LLM calls** go through `backend/app/utils/llm_client.py` — wraps OpenAI SDK with 3 retries (2s→4s backoff), strips `<think>` tags from CoT models. `chat_json()` forces `response_format={"type": "json_object"}`.

### Dual Knowledge Graph Mode

Controlled by `KNOWLEDGE_GRAPH_MODE` env var. Abstracted behind `backend/app/services/kg_adapter.py` (ABC + factory singleton):

- **`cloud`** (default): `ZepCloudAdapter` — uses Zep Cloud API. Graph IDs are arbitrary strings. Episodes are processed asynchronously by Zep (must poll `processed` flag). Requires `ZEP_API_KEY`.
- **`local`**: `GraphitiAdapter` — uses `graphiti-core` + Neo4j. Maintains a class-level asyncio event loop to bridge sync Flask ↔ async Graphiti. Uses `concurrent.futures.ThreadPoolExecutor`. Search is Cypher substring matching (not vector search). Requires `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`.

Both adapters are always installed; selection is at runtime. The `set_ontology` call dynamically generates Pydantic classes at runtime using `type(name, (EntityModel,), attrs)`.

The local mode has a custom LLM client (`backend/app/utils/graphiti_llm_client.py` → `CompatibleGraphitiClient`) that rewrites Pydantic JSON Schema in prompts to human-readable format (some LLMs confuse schema keys with values) and fuzzy-remaps response field names.

### Simulation Subprocess Architecture

Simulations run in a **separate process** — completely isolated from Flask:

```
Flask process
  └── SimulationRunner.start_simulation()
        └── subprocess.Popen("python backend/scripts/run_parallel_simulation.py ...")
              start_new_session=True  (new process group for clean kill via os.killpg)
        └── monitoring_thread (daemon)
              polls actions.jsonl every 2s → saves run_state.json
```

**IPC via filesystem** (`simulation_ipc.py`):
- Flask writes commands to `sim_dir/ipc_commands/<uuid>.json`
- Simulation script polls that directory, processes command, writes `sim_dir/ipc_responses/<uuid>.json`
- Command types: `INTERVIEW`, `BATCH_INTERVIEW`, `CLOSE_ENV`
- After simulation rounds complete, the script enters a wait loop for IPC commands (keeps env alive for ReportAgent interviews)

**State machines:**
- Project: `CREATED → ONTOLOGY_GENERATED → GRAPH_BUILDING → GRAPH_COMPLETED | FAILED`
- Simulation: `CREATED → PREPARING → READY → RUNNING → COMPLETED | STOPPED | FAILED`

All states are persisted to JSON files in `backend/uploads/` and restored on restart.

### ReportAgent (`backend/app/services/report_agent.py`)

Custom ReACT loop (no LangChain). LLM outputs `<tool_call name="...">` XML tags or `Final Answer:` prefix. Tools: `insight_forge` (deep multi-query retrieval), `panorama_search` (broad search), `quick_search`, `interview_agents` (IPC to live simulation). Max 5 tool calls per section.

Report is generated section-by-section. Frontend polls `/api/report/<id>/sections` and renders progressively. Pre-generates `report_id` before launching thread so frontend can navigate immediately.

### Frontend (`frontend/`)

- **Framework:** Vue 3 Composition API + Vite
- **Routing:** Vue Router 4 — routes map to workflow steps (see table above)
- **State:** No Vuex/Pinia. Single module-level reactive store: `store/pendingUpload.js` bridges Home page uploads to MainView
- **API layer:** `frontend/src/api/index.js` — Axios, 5-min timeout, `requestWithRetry` (3 retries, exponential backoff)
- **Dev proxy:** Vite proxies `/api` → `http://localhost:5001`
- **Graph viz:** D3 force-directed graph in `GraphPanel.vue` (left panel of MainView)

### File Upload Flow

Home.vue → `setPendingUpload(files, requirement)` → navigate to `/process/new` → MainView `onMounted` detects pending upload → `POST /api/graph/ontology/generate` (multipart) → backend saves to `uploads/projects/<id>/files/` → returns `project_id` → URL updates to `/process/<project_id>`. Allowed: pdf, md, txt, markdown. Max 50MB.

## API Response Convention

```json
{ "success": true/false, "data": {...}, "error": "error message if failed" }
```

Routes include `traceback` in error responses (even production).

## Environment Configuration

Copy `.env.example` to `.env` at project root.

**Required (always):** `LLM_API_KEY`

**Required (cloud mode, default):** `ZEP_API_KEY`

**Required (local mode):** `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`

**Key optional vars:** `LLM_BASE_URL` (default: OpenAI), `LLM_MODEL_NAME` (default: `gpt-4o-mini`), `LLM_MAX_TOKENS` (default: 4096), `KNOWLEDGE_GRAPH_MODE` (`cloud`|`local`), `OASIS_DEFAULT_MAX_ROUNDS` (default: 10), `REPORT_AGENT_MAX_TOOL_CALLS` (default: 5), `LLM_BOOST_*` (separate API key/URL/model for heavy tasks), `EMBEDDING_*` (model/dim/batch for local mode)

## Deployment

- **Docker:** `docker compose up -d` — reads `.env` from root, exposes ports 3000/5001
- **Docker + Neo4j:** `docker-compose -f docker-compose.local.yml up` — includes Neo4j with GDS + APOC plugins, Neo4j browser at `localhost:7474` (neo4j/neo4j123456)
- **CI/CD:** GitHub Actions (`.github/workflows/docker-image.yml`) builds multi-arch Docker images on git tags → `ghcr.io`
- **Health check:** `GET /health` → `{ "status": "ok" }`

## Key Data Directories

- `backend/uploads/projects/<id>/` — project files, `project.json`
- `backend/uploads/tasks/` — task state JSON files (persist across restarts)
- `backend/uploads/simulations/<id>/` — simulation config, state, run_state, actions.jsonl, ipc_commands/, ipc_responses/, reports/

## Skill routing

When the user's request matches an available skill, ALWAYS invoke it using the Skill
tool as your FIRST action. Do NOT answer directly, do NOT use other tools first.
The skill has specialized workflows that produce better results than ad-hoc answers.

Key routing rules:
- Product ideas, "is this worth building", brainstorming → invoke office-hours
- Bugs, errors, "why is this broken", 500 errors → invoke investigate
- Ship, deploy, push, create PR → invoke ship
- QA, test the site, find bugs → invoke qa
- Code review, check my diff → invoke review
- Update docs after shipping → invoke document-release
- Weekly retro → invoke retro
- Design system, brand → invoke design-consultation
- Visual audit, design polish → invoke design-review
- Architecture review → invoke plan-eng-review
- Save progress, checkpoint, resume → invoke checkpoint
- Code quality, health check → invoke health
