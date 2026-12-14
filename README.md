# CiteLens

**Evidence-grounded document intelligence | Retrieval-augmented generation (RAG)**

[![CI](https://github.com/gurralagayatri2207-ui/Cite-Lens/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/gurralagayatri2207-ui/Cite-Lens/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-009688) ![React](https://img.shields.io/badge/React-61DAFB) ![Qdrant](https://img.shields.io/badge/Vector_DB-Qdrant-DC244C) ![Docker](https://img.shields.io/badge/Docker-2496ED)

CiteLens helps users search and ask questions about text PDFs in access-controlled collections. It combines semantic retrieval, keyword search, reranking and evidence selection to return verifiable quotations with page-level citations, or abstain when evidence is insufficient.

[Features](#features) · [Architecture](#system-architecture) · [Evaluation](#retrieval-and-answer-evaluation) · [Quick start](#quick-start) · [Roadmap](#roadmap)

## Application Demo

The overview lists recent documents and compares retrieval methods by Recall@3. This workspace contains eight PDFs across three collections.

![CiteLens overview](docs/screenshots/overview.png)

<details>
<summary>AI Chat with a page citation</summary>

Hybrid retrieval and MiniLM reranking surface a passage from Johnson & Johnson’s quarterly release. The extractive answer includes the filename, page and original wording.

![AI Chat with a page citation](docs/screenshots/cited-answer.png)

</details>

<details>
<summary>Indexed document library</summary>

Each filing shows its collection, indexing status, page count and chunk count.

![Indexed document library](docs/screenshots/indexed-documents.png)

</details>

<details>
<summary>Document collections</summary>

Separate collections scope searches to earnings releases, current reports or healthcare results.

![Document collections](docs/screenshots/collections.png)

</details>

<details>
<summary>FinanceBench retrieval evaluation</summary>

This run covers the 11 of 150 questions with source documents in the earnings collection. It compares sparse, dense, hybrid and reranked retrieval with BGE-small-en-v1.5 and MiniLM. Data from [FinanceBench](https://github.com/patronus-ai/financebench) by Patronus AI (CC BY-NC 4.0).

![FinanceBench retrieval evaluation](docs/screenshots/retrieval-evaluation.png)

</details>

<details>
<summary>Administration and audit history</summary>

Administrators can check the active models, review local demo roles and trace recent uploads and evaluations.

![Administration and audit history](docs/screenshots/administration.png)

</details>

## Features

| Capability | Implementation |
| --- | --- |
| Document intelligence | PDF parsing, chunking, page metadata and indexing |
| Hybrid retrieval | Dense BGE embeddings, sparse keyword search and reciprocal rank fusion |
| Reranking | MiniLM cross-encoder with pinned CPU ONNX models |
| Grounded answers | Exact quotations, source-page references and abstention |
| Access control | JWT authentication, collection memberships and audit records |
| Background ingestion | Inline processing or Redis/RQ workers |
| Evaluation | Retrieval quality, fact accuracy, citation precision and latency |
| User interface | Document library, chat, collections, evaluation and administration |

## System architecture

```mermaid
flowchart TD
    UI[React UI] --> API[FastAPI and access checks]
    API --> ING[PDF ingestion]
    ING --> JOB[Inline or RQ worker]
    JOB --> PARSE[Parse and chunk]
    PARSE --> EMB[BGE dense and sparse vectors]
    EMB --> Q[(Qdrant)]
    API --> DB[(SQLite or PostgreSQL)]
    API --> RET[Hybrid search and RRF]
    Q --> RET
    RET --> RR[MiniLM reranker]
    RR --> SEL[Evidence selector / optional LLM]
    SEL --> CHECK[Citation validation and abstention]
    CHECK --> UI
```

The default answer provider selects evidence deterministically. Optional local or hosted LLMs select source IDs; the server renders exact quotations rather than unrestricted generated text.

## Retrieval and answer evaluation

Measured on synthetic-v2: 24 pages, 16 supported questions and four unsupported questions, using BGE and MiniLM ONNX models.

| Retrieval mode | Recall@3 | MRR@3 | Fact accuracy | Median latency |
| --- | ---: | ---: | ---: | ---: |
| Sparse | 75.00% | 0.7500 | 75.00% | 8.10 ms |
| Dense | 100.00% | 0.9583 | 75.00% | 79.78 ms |
| Hybrid | 93.75% | 0.8438 | 75.00% | 64.17 ms |
| Hybrid + rerank | 100.00% | 0.8854 | 81.25% | 1,026.90 ms |

Hybrid with reranking achieved **81.25% citation-page precision**, **100% verbatim groundedness** and **100% abstention on the four unsupported questions**. Dense retrieval had the highest MRR; reranking improved fact accuracy at a CPU latency cost. These are development-benchmark results, not production guarantees.

[Raw evaluation results](docs/eval/synthetic_onnx_onnx.json) · [Engineering audit](docs/audit.md)

## Technology stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3.11, FastAPI, SQLAlchemy, Alembic |
| Retrieval | BGE, Qdrant, sparse retrieval, RRF, MiniLM, ONNX |
| Generation | Extractive selector, optional Ollama / OpenAI-compatible providers |
| Data and jobs | SQLite, PostgreSQL, Redis, RQ |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Delivery | uv, Docker Compose, GitHub Actions, optional OpenTelemetry |
| Testing | pytest, frontend tests, Ruff, mypy |

## Engineering highlights

- Collection access is checked on document, evaluation and historical conversation reads.
- Model revisions and checksums are pinned; stale or incompatible vector records are filtered.
- Citations retain document, chunk, page and exact quote provenance.
- Failed ingestion can be retried; invalid provider output triggers abstention.
- Local CPU inference avoids mandatory paid API credentials.

## Quick start

Install Python 3.11, uv and Node 22. For a fresh local checkout in PowerShell:

```powershell
Copy-Item .env.example .env
uv sync --frozen
uv run python -m atlasrag.embeddings.onnx
uv run python scripts/create_admin.py admin@example.com
uv run uvicorn atlasrag.api.app:app_factory --factory --host 127.0.0.1 --port 8000
```

In a separate terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open [CiteLens](http://localhost:5173), sign in, create a collection, upload a text PDF and wait for indexing. Ask a question and inspect its citations. The first model download requires network access. The expanded reference below covers external services, secrets and model configuration.

## Repository structure

```text
Cite-Lens/
├── src/atlasrag/       # API, ingestion, retrieval, RAG, evaluation and jobs
├── frontend/          # React application
├── migrations/        # Database migrations
├── scripts/           # Administration, benchmarks and smoke tests
├── tests/             # Unit and integration tests
├── e2e/               # Browser smoke test
├── infra/             # Container definitions
├── docs/              # Architecture, audits and evaluation artifacts
└── compose.yaml
```

## Testing and verification

```sh
uv run ruff check .
uv run mypy
uv run pytest
uv run python scripts/run_eval.py --synthetic --embedder onnx --reranker onnx
```

See [CI history](https://github.com/gurralagayatri2207-ui/Cite-Lens/actions) and [project progress](PROJECT_PROGRESS.md). A local OpenAI-compatible Qwen smoke test returned the expected warranty quotation; it was a single example, not a general LLM benchmark.

## Roadmap

- [x] Text PDF indexing, hybrid search, reranking and page citations
- [x] Local synthetic evaluation and optional local LLM integration
- [ ] Held-out FinanceBench evaluation and latency optimization
- [ ] Multi-turn reasoning, OCR and robust table extraction
- [ ] Full Compose application verification and browser smoke testing
- [ ] Deployment, stronger tenant isolation and operational security

This is an evidence-selection RAG application, not an autonomous agent or a production-certified enterprise service.

## Documentation

[Architecture](docs/architecture.md) · [Audit](docs/audit.md) · [Dataset terms](docs/datasets.md) · [Project progress](PROJECT_PROGRESS.md) · [License](LICENSE)

## Detailed setup and API reference

<details>
<summary>Expand original configuration, Docker, provider, API and evaluation instructions</summary>

Ask questions about text PDFs in access-controlled collections. The Python package and environment variables retain the original AtlasRAG names. See [audit and limitations](docs/audit.md), [architecture](docs/architecture.md) and [measured results](docs/eval/synthetic_onnx_onnx.json).

## Run locally

From the folder containing pyproject.toml, use Python 3.11, uv and Node 22. The following commands work in PowerShell. Keep an existing .env if already configured. For a fresh checkout run

```powershell
Copy-Item .env.example .env
uv sync --frozen
uv run python -m atlasrag.embeddings.onnx
uv run python scripts/create_admin.py admin@example.com
uv run uvicorn atlasrag.api.app:app_factory --factory --host 127.0.0.1 --port 8000
```

In another terminal run

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173 and sign in. Create a collection, select it in Document Library, upload a PDF and wait for INDEXED. In AI Chat choose a collection and ask a specific question. Check each quote against its page. Settings shows the active models. The first model download needs Hugging Face access. Both quantized CPU models use pinned revisions and SHA-256 checks. No API key is needed.

The example uses embedded Qdrant, SQLite and one API process. Without .env, Python falls back to the hashing fixture and disables reranking. After changing embeddings use a fresh ATLAS_QDRANT_COLLECTION and reindex all PDFs. Reusing an incompatible index can break search. Enable demo users only with disposable development databases.

## Docker Compose

With Docker Desktop running, copy .env.example to .env if needed. Set ATLAS_JWT_SECRET to the output of `uv run python -c "import secrets; print(secrets.token_hex(32))"`. Use ATLAS_ENV=production to require a non-default secret and disable demo seeding. Keep local database credentials and ports private.

```powershell
docker compose up -d postgres qdrant redis
docker compose --profile app up -d --build
docker compose logs api worker
docker compose exec api python scripts/create_admin.py admin@example.com
```

Wait for Uvicorn startup before creating the admin. The UI runs on port 5173 and API on 8000. Compose overrides database, queue and vector URLs, applies migrations and shares uploads with the RQ worker. To stop without deleting stored data use `docker compose --profile app down`. For host processes with only infrastructure running, set ATLAS_DATABASE_URL=postgresql+psycopg://atlas:atlas@localhost:5432/atlasrag and ATLAS_QDRANT_URL=http://localhost:6333, run `uv run alembic upgrade head` and use the local commands above. Keep inline mode on Windows or use the Linux container worker.

## Answer providers

The default extractive selector takes the highest ranking eligible sentence. Hosted or local LLMs select up to four source IDs, then the server renders exact quotations with inline markers. This design limits answers to evidence selection. It cannot produce free-form summaries or compute financial ratios.

* For a local model run `ollama pull llama3.1:8b` and set ATLAS_LLM_PROVIDER=ollama. Set ATLAS_OLLAMA_URL to the local server reachable from the API (http://localhost:11434 on the host). Only use a trusted local endpoint.
* For OpenAI set ATLAS_LLM_PROVIDER=openai, ATLAS_ALLOW_EXTERNAL_LLM=true, ATLAS_OPENAI_MODEL=gpt-4o-mini and inject ATLAS_OPENAI_API_KEY at runtime. This sends questions and selected excerpts to the provider. The endpoint must support chat completions and JSON object responses.

For a loopback smoke test run `uv run python scripts/smoke_local_llm.py --model llama3.1:8b` with Ollama running. Use `--provider openai --port 8080 --model local` for a compatible local server without authentication. The smoke test uses an isolated temporary PDF and no hosted API key.

Restart after configuration changes. Invalid output, empty evidence and provider failure cause abstention. Possible conflicts return multiple quotes and a warning. Heuristics can miss contradictions or decline relevant evidence.

## Evaluation and checks

```powershell
uv run python scripts/run_eval.py --synthetic --embedder onnx --reranker onnx
uv run ruff check .
uv run mypy
uv run pytest
cd frontend
npm test
npm run build
```

The generator writes independent PDF files and labels under ignored data/benchmarks. Only PDF text enters the temporary Qdrant index. The synthetic evaluation uses the extractive selector and measures warm in-process question latency including retrieval. Compare sparse keyword baseline, dense, hybrid RRF and hybrid with MiniLM. Gold is one document-page per supported query. Precision divides by three even for short lists. MRR is truncated at three. Fact accuracy counts missing answers as errors and checks for the expected token. Citation precision checks the gold page. Groundedness checks exact text and provenance among answered supported cases. Unsupported questions have their own abstention rate. This small development set is insufficient for production quality estimates.

For optional FinanceBench retrieval evaluation run `uv run python scripts/download_financebench.py` then `uv run python scripts/run_eval.py --embedder onnx --reranker onnx`. See [dataset terms](docs/datasets.md). The API uses uploaded PDFs with matching filenames. Benchmark annotations stay out of generation.

Integration tests require dedicated disposable services. ATLAS_TEST_DATABASE_URL points to a database whose tables tests **drop**, ATLAS_TEST_REDIS_URL to an empty test queue and ATLAS_TEST_QDRANT_URL to a test server. Set ATLAS_TEST_EMBEDDER=onnx to exercise BGE in the queue test. CI provisions isolated services.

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


Login accepts email and password as JSON. Send the returned access_token as Authorization Bearer. Upload multipart field file, then poll GET /documents/{id} until INDEXED or FAILED. Retry failed work via reindex. Duplicate content within a collection returns 409. Unauthorized collection IDs return 404. Rate limits return 429 and Retry-After.

Example POST /api/v1/chat body

```json
{"question":"Where is the warehouse?","mode":"hybrid","top_k":5,"rerank":true}
```

Omitting collection_ids searches all accessible collections. An empty list searches none. Chat allows 1 to 20 hits and search allows 1 to 50 with query instead of question. Each citation includes marker, document_id, document_name, chunk_id, page (one-based) and quote. Check abstained, reason and warnings before displaying the answer. Conversations persist turns but do not feed history to the model.

## Operations

The API records route templates, status, request ID and duration as JSON. For OTLP HTTP traces install `uv sync --extra tracing` and export OTEL_EXPORTER_OTLP_ENDPOINT and OTEL_SERVICE_NAME in the process environment. Run uv commands with --extra tracing to retain optional dependencies. Configure TLS, trusted proxy addresses, centralized throttling, separate database credentials, private service networks, backup and retention policies before shared deployment. The example is for local use.

## Verification

The local OpenAI-compatible integration passed a PDF smoke test with Qwen2.5-0.5B-Instruct Q4_K_M in llama.cpp. It returned the correct 18-month warranty quotation from page 2. This single check used a revised prompt after the initial version abstained. It provides no general LLM quality estimate. To reproduce, download the q4_k_m.gguf file from Qwen/Qwen2.5-0.5B-Instruct-GGUF into data/models/qwen-test.gguf. From PowerShell run

```powershell
docker run --rm -d --name citelens-local -p 127.0.0.1:12440:8080 --mount "type=bind,source=$($PWD.Path)\data\models\qwen-test.gguf,target=/model.gguf,readonly" ghcr.io/ggml-org/llama.cpp@sha256:1eef6a3a759a0c400eb31cd67ce1a2b881be9fb5f0e1d35368909d2f14fd3316 -m /model.gguf -c 2048 -t 2 --host 0.0.0.0
docker logs citelens-local
# Once the server reports model loaded
uv run python scripts/smoke_local_llm.py --provider openai --port 12440 --model local
docker stop citelens-local
```

See [project progress](PROJECT_PROGRESS.md). Ollama, full Compose application startup, hosted OpenAI, remote trace export, optional Docling and sentence-transformers, browser smoke tests, FinanceBench and hosted CI remain unverified in this revision.

</details>
