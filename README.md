# AtlasRAG

Enterprise Retrieval-Augmented Generation over financial and legal documents. Upload PDFs into access-controlled
collections, ask questions, and get answers that cite the **document and page** they came from - or an explicit
refusal when the documents don't support an answer.

> **Read this first - what is verified and what is not.** This README only claims what was actually run. See
> [Verification status](#verification-status) for the exact list. In short: the backend, API, auth/isolation,
> ingestion, Qdrant hybrid retrieval, PostgreSQL migration, RQ job path, frontend build and tests were run and pass.
> The `bge-small` embedder, Docling parser, cross-encoder reranker, Ollama/OpenAI generation, Docker Compose stack,
> Playwright, k6 and the CUAD dataset were **written but could not be run** in the build sandbox (no Hugging Face,
> Zenodo or Docker daemon access). Until you enable a real embedder and LLM, the app runs in an **offline fixture
> mode** whose retrieval and answer quality are intentionally limited and clearly labelled in the UI.

---

## Contents
1. [Features](#features) · 2. [Architecture](#architecture) · 3. [Quick start (no Docker)](#quick-start-no-docker)
4. [Docker Compose](#docker-compose-full-stack) · 5. [Real models](#turning-on-real-models) · 6. [Configuration](#configuration)
7. [Data](#data-financebench-and-cuad) · 8. [Evaluation](#evaluation) · 9. [API](#api) · 10. [Security](#security-model)
11. [Tests and CI](#tests-and-ci) · 12. [Project layout](#project-layout) · 13. **[Publish to GitHub](#publish-to-github)**
14. [Verification status](#verification-status) · 15. [Limitations and roadmap](#limitations-and-roadmap) · 16. [Licence](#licence-and-attribution)

## Features
- **Ingestion pipeline**: upload validation (extension, size, `%PDF-` magic bytes, filename sanitising) -> SHA-256 duplicate
  detection -> background job -> parse -> structure-aware chunking (never crosses a page, tables kept apart) -> embeddings ->
  Qdrant (vectors) + SQL (metadata) -> status `UPLOADED -> QUEUED -> PROCESSING -> INDEXED | FAILED`. Re-index is idempotent
  (old vectors removed first; version incremented). Corrupt PDFs end as `FAILED` with an error, never a crash.
- **Retrieval**: dense, sparse (BM25-style, hashed) and **hybrid (dense + sparse fused with Reciprocal Rank Fusion)** in Qdrant;
  optional cross-encoder reranker.
- **Grounded answers**: numbered sources in the prompt; `[n]` markers in the answer are validated against the retrieved chunks
  (invented markers are dropped; an answer with no valid citation is replaced by *"I couldn't verify this information from the
  available documents."*). Retrieved text is treated as untrusted data and instruction-like phrases are neutralised.
- **Deterministic finance math** (`rag/finance.py`, `Decimal`): the model never does arithmetic.
- **Access control**: roles `ADMIN` / `ANALYST` / `VIEWER`; collection membership enforced **inside the vector query**, not only in the API.
- **Evaluation**: Recall@3/5/10, MRR, nDCG@10 for dense vs sparse vs hybrid vs hybrid+rerank on FinanceBench evidence pages.
- **UI**: Overview, AI Chat, Document Library, Collections, Evaluation, Administration, Settings.

## Architecture
```
 React/Vite UI ──HTTP/JSON──▶ FastAPI (api/) ── JWT auth, RBAC, collection scoping
                                  │
        upload ───────────────────┤                      ask
          ▼                       │                       ▼
   validate+sha256            enqueue job             RagService
          │                       │                  retrieve ─▶ (rerank) ─▶ LLM ─▶ validate citations ─▶ answer|abstain
          ▼                       ▼                       │
     files on disk        inline task | RQ+Redis          ▼
                                  ▼                  Qdrant  (dense + sparse, filter collection_id)
                      parse ▶ chunk ▶ embed ─────────────▲
                                  │
                                  ▼
                        SQL: users, collections, documents, conversations, messages, evaluations, audit_log
                        (SQLite for dev, PostgreSQL for real use; Alembic migrations)
```
Pluggable interfaces: `DocumentParser` (PyMuPDF | Docling), `Embedder` (hashing fixture | bge-small), `Reranker`
(none | cross-encoder | lexical fixture), `LLM` (extractive offline | Ollama | OpenAI-compatible, opt-in).

## Quick start (no Docker)
Needs: **Python 3.11**, [uv](https://docs.astral.sh/uv/), **Node 20+**. Nothing else - SQLite and an embedded Qdrant are used.
```bash
git clone <your-repo-url> atlasrag && cd atlasrag     # or just `cd` into the folder you were given
uv sync                                               # backend deps (creates .venv, uses uv.lock)
cp .env.example .env
# edit .env: set ATLAS_SEED_DEMO_USERS=true for local demo accounts

# terminal 1 - API on http://localhost:8000  (docs at /docs)
make api            # == ATLAS_SEED_DEMO_USERS=true uv run uvicorn atlasrag.api.app:app_factory --factory --reload --port 8000

# terminal 2 - UI on http://localhost:5173
cd frontend && npm ci && npm run dev
```
Demo logins (**development only**, password `atlasrag-demo-1`): `admin@atlasrag.local`, `analyst@atlasrag.local`, `viewer@atlasrag.local`.
They exist only when `ATLAS_ENV=development` **and** `ATLAS_SEED_DEMO_USERS=true`. Do not enable this in a real deployment.

First run: sign in as analyst -> Collections -> create "Filings" -> Document Library -> choose it -> Upload PDF -> wait for `INDEXED`
-> AI Chat.

Sample real documents (FinanceBench 10-Ks, CC BY-NC 4.0):
```bash
make data            # downloads questions + all 84 PDFs (~160 MB) into data/benchmarks/ (git-ignored)
```

## Docker Compose (full stack)
**Not run in the build sandbox (no Docker daemon). `docker compose config` syntax was the only check possible.**
```bash
cp .env.example .env            # set ATLAS_JWT_SECRET to `openssl rand -hex 32`; ATLAS_ENV=production disables demo users
docker compose up -d postgres qdrant redis                   # infrastructure only
docker compose --profile app up --build                      # + api, worker, web (nginx on :5173)
```
All ports bind to `127.0.0.1`. With Compose, ingestion uses `ATLAS_QUEUE_MODE=rq` (Redis worker) and a Qdrant **server**
(embedded Qdrant can only be opened by one process, so `rq` mode refuses to start with it). To create the first admin when
demo users are off, see [Creating the first admin](#creating-the-first-admin).

### Creating the first admin
```bash
uv run python scripts/create_admin.py admin@yourco.com            # prompts for a password (min 10 chars)
```

## Turning on real models
Defaults are offline fixtures so the project runs with zero downloads. For real quality:

| Capability | How | Status here |
|---|---|---|
| Embeddings `BAAI/bge-small-en-v1.5` | `uv sync --extra bge`, `ATLAS_EMBEDDER=bge` (downloads weights from Hugging Face on first use) | **written, unverified** (HF blocked) |
| Re-index after changing embedder | change of embedder changes vector size: use a new `ATLAS_QDRANT_COLLECTION`, then **Reindex** every document | n/a |
| Reranker | `uv sync --extra rerank`, `ATLAS_RERANKER=cross-encoder` | **unverified** |
| Docling parsing | `uv sync --extra docling`, `ATLAS_PARSER=docling` | **unverified** |
| Local LLM (Ollama) | `ollama pull llama3.1:8b`, `ATLAS_LLM_PROVIDER=ollama` | **unverified** (no Ollama) |
| Hosted LLM | `ATLAS_LLM_PROVIDER=openai`, `ATLAS_ALLOW_EXTERNAL_LLM=true`, `ATLAS_OPENAI_API_KEY=...` | **unverified**; sends document excerpts to a third party, so it is off by default |

## Configuration
All variables are prefixed `ATLAS_` (see `.env.example` for the annotated list). Key ones: `ENV`, `DATABASE_URL`, `QDRANT_URL`
(`path:<dir>` | `memory` | `http://host:6333`), `QUEUE_MODE` (`inline` | `rq`), `EMBEDDER`, `RERANKER`, `LLM_PROVIDER`,
`ALLOW_EXTERNAL_LLM`, `PARSER`, `JWT_SECRET` (**required outside development** - the app refuses to start with the dev default),
`MAX_UPLOAD_MB`, `CORS_ORIGINS`.

Database: `uv run alembic upgrade head` for PostgreSQL (the dev server auto-creates tables only when `ATLAS_ENV=development`).

## Data: FinanceBench and CUAD
- **FinanceBench** (implemented): `scripts/download_financebench.py` -> `data/benchmarks/financebench/` with a SHA-256
  `manifest.json` and a missing-documents report. Licence **CC BY-NC 4.0 (non-commercial)**. Benchmark answers/evidence are never indexed
  or put in prompts. Details: [docs/datasets.md](docs/datasets.md).
- **CUAD** (not implemented): the build sandbox could not reach Zenodo. Instructions to add it are in the same doc.

## Evaluation
```bash
make data && make eval                      # offline fixture embedder; ~minutes. Results -> docs/eval/*.md|json
EMBEDDER=bge RERANKER=cross-encoder make eval   # real run, needs Hugging Face access
```
Or in the UI: Evaluation -> pick the collection containing the FinanceBench PDFs -> *Run*. Gold relevance is the benchmark's evidence
`(document, page)`; retrieval is over the whole collection. Every result records the embedder, so fixture numbers cannot be mistaken for bge.

**Recorded results: none.** The full 84-PDF fixture run was started in the build sandbox but did not finish (embedded Qdrant filters in Python, so
~1,000 filtered queries over tens of thousands of chunks are very slow). No retrieval numbers are claimed. Run `make eval` yourself (preferably against a
Qdrant server and, for meaningful numbers, with `EMBEDDER=bge`); results are written to `docs/eval/`.

## API
Base `/api/v1`, OpenAPI at `/docs`. Bearer JWT from `POST /auth/login`.

| Area | Endpoints |
|---|---|
| auth | `POST /auth/login`, `GET /auth/me` |
| collections | `GET/POST /collections`, `GET /collections/{id}`, `PUT /collections/{id}/members` (admin), `DELETE /collections/{id}` (admin) |
| documents | `POST /collections/{id}/documents` (multipart `file`), `GET /documents`, `GET /documents/{id}`, `POST /documents/{id}/reindex`, `DELETE /documents/{id}` |
| retrieval | `POST /retrieval/search` |
| chat | `POST /chat`, `GET /conversations`, `GET /conversations/{id}` |
| evaluations | `POST /evaluations`, `GET /evaluations`, `GET /evaluations/{id}` |
| admin | `GET/POST /admin/users`, `PATCH /admin/users/{id}`, `GET /admin/audit`, `GET /admin/stats` |
| health | `GET /health`, `GET /health/ready` |

```bash
T=$(curl -s -X POST localhost:8000/api/v1/auth/login -H 'content-type: application/json' \
     -d '{"email":"analyst@atlasrag.local","password":"atlasrag-demo-1"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
CID=$(curl -s -X POST localhost:8000/api/v1/collections -H "Authorization: Bearer $T" -H 'content-type: application/json' \
     -d '{"name":"Filings"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X POST localhost:8000/api/v1/collections/$CID/documents -H "Authorization: Bearer $T" -F file=@data/benchmarks/financebench/pdfs/3M_2018_10K.pdf
curl -s -X POST localhost:8000/api/v1/chat -H "Authorization: Bearer $T" -H 'content-type: application/json' \
     -d '{"question":"What was 3M capital expenditure in 2018?","collection_ids":["'$CID'"]}'
```
A chat reply contains `answer`, `abstained`, `reason`, and `citations[]` (`document_name`, `page`, `quote`, `chunk_id`).

## Security model
- Passwords hashed with bcrypt; JWT (HS256, 60 min). Failed/successful logins and all mutations are written to `audit_log`.
- A user can only reach collections they own or are a member of (admins: all). Other tenants' collections return **404**, not 403.
  The collection filter is part of every Qdrant query; an empty scope returns nothing.
- Uploads: PDF only, size-capped, magic-byte checked, filename sanitised, stored under server-generated names.
- Prompt injection: sources are labelled untrusted, instruction-like phrases are neutralised, uncited output is rejected.
- Uploaded documents are **never sent to an external provider** unless `ATLAS_ALLOW_EXTERNAL_LLM=true` and a provider is selected.
- Production checklist: set `ATLAS_ENV=production`, a real `ATLAS_JWT_SECRET`, use PostgreSQL + Qdrant server, put TLS in front,
  keep demo users off, restrict `ATLAS_CORS_ORIGINS`. No rate limiting or SSO is implemented (see limitations).

## Tests and CI
```bash
make check            # ruff + mypy + pytest + vitest + vite build  (what CI runs)
uv run pytest                                                             # SQLite
ATLAS_TEST_DATABASE_URL=postgresql+psycopg://atlas:atlas@localhost:5432/atlasrag uv run pytest   # PostgreSQL
ATLAS_TEST_REDIS_URL=redis://localhost:6379/0 uv run pytest -m integration                        # RQ job via real Redis
```
GitHub Actions (`.github/workflows/ci.yml`) runs backend lint/types/tests on PostgreSQL + Redis, the migration check, and the frontend
build + tests. **The workflow file has not been executed yet** (it runs the first time you push).

## Project layout
```
src/atlasrag/  config.py container.py
  ingestion/   parser.py chunker.py service.py        embeddings/  base.py sparse.py
  retrieval/   store.py service.py rerank.py          llm/         base.py
  rag/         pipeline.py finance.py                 evaluation/  metrics.py runner.py
  api/         app.py routes.py deps.py schemas.py    db/ auth/ jobs/ bench/
migrations/  tests/  scripts/  frontend/  infra/  docs/  .github/workflows/
```

## Publish to GitHub
This folder is already a git repository on branch `main` with the work committed. **Nothing has been pushed anywhere** - pushing needs your
account, so you do it:

1. Create an **empty** repository on GitHub (no README/licence) - e.g. `https://github.com/<you>/atlasrag`.
2. From this folder, either run the guarded helper:
   ```bash
   ./scripts/publish_to_github.sh https://github.com/<you>/atlasrag.git      # or git@github.com:<you>/atlasrag.git
   ```
   (it refuses if secrets/datasets/DBs are tracked, shows the target, and asks you to type `push`), **or** do it by hand:
   ```bash
   git remote add origin https://github.com/<you>/atlasrag.git
   git push -u origin main
   ```
3. If the folder arrived **without** its `.git` directory (e.g. from a zip that dropped it): `git init -b main && git add -A && git commit -m "Initial commit" && git remote add origin <url> && git push -u origin main`.
4. Optional: to use your own identity on the history, `git rebase -r --root --exec 'git commit --amend --reset-author --no-edit'` before pushing.
5. CI starts automatically on push. No secrets are required for the default configuration. Datasets and `.env` are git-ignored; keep it that way
   (FinanceBench is non-commercial licensed - do not commit it).

## Verification status
| Area | Status | Evidence |
|---|---|---|
| Parser (PyMuPDF), chunker, hashing embedder, sparse encoder | verified | unit tests; run on 84 real 10-K PDFs |
| Qdrant dense/sparse/hybrid-RRF + filters (embedded mode) | verified | tests + live run |
| Collection isolation (API + retrieval) | verified | `tests/test_api.py` |
| Auth, RBAC, upload validation, dedupe, FAILED handling, reindex/delete | verified | 15 pytest cases |
| PostgreSQL 16: Alembic up/down/up, `alembic check`, full test suite | verified | local PG 16 |
| RQ + real Redis ingestion job | verified in-process (`SimpleWorker`) | `tests/test_queue_integration.py` |
| Live API upload -> index -> cited chat on a real 10-K | verified | manual smoke test |
| Frontend typecheck + build + 3 component tests | verified | `npm run build`, `npm test` |
| Qdrant **server** mode, multi-process worker, Docker Compose, Dockerfiles | **not run** | no Docker daemon |
| bge-small, cross-encoder, Docling | **not run** | Hugging Face unreachable |
| Ollama / OpenAI generation | **not run** | no model access |
| CUAD | **not done** | Zenodo unreachable |
| Playwright E2E, k6 load, GitHub Actions run | **not done** | not built/run |

## Limitations and roadmap
- Offline default = lexical hashing embedder + extractive answerer: good for exercising the pipeline, **not** a quality demonstration.
- Scanned PDFs (no text layer) fail with a clear error; OCR is not enabled. Tables are kept as text blocks, not structured.
- Embedded Qdrant filters in Python and is slow on large corpora (the full 84-document eval takes tens of minutes); use the Qdrant server.
- No rate limiting, SSO/OIDC, password reset, per-document ACLs, streaming responses, or refresh tokens.
- Answer-quality evaluation (faithfulness, answer accuracy vs. FinanceBench answers) is **not implemented**; only retrieval metrics are.
- Roadmap: real-model evaluation run, CUAD ingestion, Playwright + k6, OCR, streaming chat, OIDC, structured-table extraction.

## Licence and attribution
Code: MIT (see `LICENSE`). FinanceBench data: CC BY-NC 4.0 (Patronus AI) - non-commercial only, not redistributed in this repo.
