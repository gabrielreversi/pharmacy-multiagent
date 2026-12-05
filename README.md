# Pharmacy Agent System

Multi-agent assistant for a regional pharmacy network. Staff ask questions in natural language; the system routes each request to the right specialist (sales data, drug leaflets, or prescription reading).

## Business objective

This project started from a real operational pain: local pharmacy networks need one place where three internal audiences get answers without jumping between spreadsheets, PDF leaflets, and phone calls.

| Audience | What they need |
|---|---|
| **Store / regional managers** | Fast answers on sales, revenue, stock and other operational KPIs — without waiting for a report. |
| **Pharmacists** | Direct access to medication leaflets (dosage, contraindications, side effects) from the same chat. |
| **Store clerks / pharmacists** | Scan a prescription, identify prescribed medicines, check store availability, and surface contraindications or possible generic substitutes. |

The product goal is a single conversational entry point that understands the intent and delegates to specialized agents.

## Current status

| Area | Status |
|---|---|
| Orchestration (classifier + supervisor + graph) | Ready |
| Document ingestion (PDF → Blob → Redis → chunk/embed → Qdrant) | Ready |
| RAG agent (leaflet Q&A with citations) | Ready |
| SQL agent (sales analytics over Postgres) | Ready |
| Sales schema + CSV loader | Ready |
| OCR / prescription agent | Stub only |
| Frontend | Placeholder |
| Classifier accuracy (Portuguese) | Known gap — supervisor can still route correctly |

**Working end-to-end today:** ask about drug leaflets (RAG) or sales data (SQL) via `POST /ask`. Prescription scanning is not implemented yet.

## Architecture overview

```
User → FastAPI (/ask)
         → Classifier (laya)        # intent hint: RAG | SQL | OCR | NORMAL
         → Supervisor (LLM)         # chooses agent, may answer greetings itself
         → Agents
              RAG  → Qdrant + Azure embeddings + Azure chat
              SQL  → generate SQL → validate (sqlglot) → Postgres (read-only)
              OCR  → stub
```

Local stack is orchestrated with Docker Compose: `backend`, `worker`, `postgres`, `redis`, `qdrant`.

## Architecture diagrams

### Document ingestion pipeline

![Document ingestion pipeline](images/pharmacy-ingestion-ppl.png)

Leaflet PDFs are ingested asynchronously so the upload request never waits for extraction or embedding.

1. The client sends one or more PDFs to the **Upload Service** (`POST /documents`).
2. The service stores the original file in **Azure Blob Storage**, writes metadata and the blob path to **PostgreSQL**, and enqueues a message with `XADD` on a **Redis Stream**.
3. An **ingestion worker** consumes the stream (`XREADGROUP` / `XACK`), updates document status/stage in Postgres, and runs the **IngestionPipeline**.
4. Inside the pipeline: **Extract** (PDF → markdown), **Chunk**, **Embed**, then **Index**. Intermediate artifacts (`content.md`, chunk payloads) are written back to Blob as checkpoints.
5. Vectors and payload metadata land in **Qdrant**, ready for the RAG agent.

Postgres is the source of truth for status; Redis only notifies that work exists. Failed documents are isolated, and checkpoints allow a retry to resume from the last completed stage.

## Tech stack

| Layer | Technology |
|---|---|
| **API** | FastAPI, Uvicorn |
| **Orchestration** | LangGraph (supervisor loop), LangChain |
| **Classifier** | laya (`convaiinnovations/laya`) |
| **LLM / embeddings** | Azure OpenAI (chat + `text-embedding-3-small`) |
| **Vector DB** | Qdrant |
| **Relational DB** | PostgreSQL + Alembic + SQLAlchemy |
| **SQL safety** | sqlglot validation + read-only DB role (`user_role_db`) |
| **Queue** | Redis Streams |
| **Object storage** | Azure Blob Storage |
| **PDF extraction** | pymupdf4llm |
| **Local runtime** | Docker Compose, Poetry |

## Repository structure

```
phermacy-agent-system/
├── backend/                 # API, workers, agents, migrations
│   ├── migrations/          # Alembic schema versions
│   ├── src/
│   │   ├── aplication/      # FastAPI app and HTTP routes (/ask, /documents)
│   │   ├── agents/          # RAG, SQL, OCR agent entrypoints
│   │   ├── orchestrator/    # LangGraph graph, classifier node, supervisor
│   │   ├── services/        # Domain services (retrieval, sql, ingestion, llm, …)
│   │   ├── infra/           # Postgres, Qdrant, Redis, Blob adapters
│   │   ├── workers/         # Async ingestion worker
│   │   ├── scripts/         # Ops scripts (e.g. load_sales)
│   │   └── tests/           # Pytest suites
│   ├── Dockerfile
│   └── pyproject.toml
├── docs/sdd/                # Software Design Documents (SDD-001…)
├── mock_data/               # Synthetic sales CSVs for local load
├── frontend/                # UI placeholder
├── docker-compose.yml
└── .env.example
```

### What goes where

- **`aplication/`** — HTTP surface only; keeps transport concerns out of agents.
- **`orchestrator/`** — graph wiring, classification, supervision and retry loop.
- **`agents/`** — thin adapters that call services and return `agent_output`.
- **`services/`** — business logic (retrieval, SQL generation/validation, response formatting, ingestion pipeline).
- **`infra/`** — external systems (DB, Qdrant, Redis, Blob).
- **`workers/`** — long-running jobs (document ingestion).
- **`migrations/`** — database evolution; required for every environment.
- **`docs/sdd/`** — design decisions per feature slice.

## Quick start (local)

1. Copy `.env.example` → `.env` and fill Azure + passwords.
2. From the repo root:

```bash
docker compose up -d --build
```

3. Load sales mock data (once the sales migration is applied):

```bash
cd backend/src
set -a; source ../../.env; set +a
../.venv/bin/python -m scripts.load_sales \
  ../../mock_data/MOCK_DATA.csv \
  ../../mock_data/MOCK_DATA_2.csv
```

4. Open API docs: `http://localhost:8000/docs`