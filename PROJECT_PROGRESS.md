# PROJECT_PROGRESS

## 2026-12-13 CiteLens reliability review

- SQLite and embedded Qdrant passed 26 tests with the Redis case skipped. Disposable PostgreSQL 16, Redis 7 and Qdrant 1.20 passed 27 tests. The service-backed suite uses PostgreSQL for API tests, plus a SimpleWorker job with Redis, ONNX BGE and server Qdrant. Alembic upgrade and schema check passed.
- Ruff and mypy passed. Four Vitest tests, TypeScript and production Vite build passed. Vite warned about a large JS bundle. Compose configuration validated with the example environment and no service env-file expansion.
- Measured synthetic-v2 results in docs/eval/synthetic_onnx_onnx.json. Reranking improved fact accuracy to 13 of 16 from 12 of 16 for sparse search. Four unsupported questions were declined. The dataset was developed alongside these changes and is too small for production claims.
- A local llama.cpp server running Qwen2.5-0.5B-Instruct via the OpenAI-compatible adapter passed a real two-page PDF smoke check after prompt revision. Seventeen focused tests passed again after this prompt change. Temporary services were stopped.
- Full Compose app startup, hosted OpenAI, Ollama, trace export, optional Docling and sentence-transformers paths, FinanceBench, Playwright and hosted Actions remain unverified. See docs/audit.md for residual risks.

## Prior build record

Last updated: 2026-12-02. Honest status per milestone: **Done** = implemented and run; **Partial** = implemented, part not run; **Not done**.

| # | Milestone | Status | Notes |
|---|---|---|---|
| M0 | Repo, env, tooling | Done | uv + uv.lock, ruff, mypy, pytest, Makefile, compose.yaml, Dockerfiles, CI file (CI not yet executed on GitHub) |
| M1 | FinanceBench acquisition | Done | 150 questions + 84/84 PDFs downloaded, SHA-256 manifest, missing-doc report. Evidence pages are 0-indexed (verified) |
| M2 | Parsing | Partial | PyMuPDF verified on 84 PDFs. Docling adapter written, **unverified** (HF blocked) |
| M3 | Chunking | Done | page-bounded, heading/table aware, deterministic ids; unit tested |
| M4 | Embeddings + Qdrant | Partial | embedded Qdrant dense+sparse verified. bge-small provider **unverified**; hashing fixture is lexical only. Qdrant server mode not run |
| M5 | RAG with citations | Partial | citation validation, abstention, injection neutralisation, Decimal math verified. Ollama/OpenAI providers **unverified**; offline extractive answerer is weak by design |
| M6 | Hybrid retrieval + rerank | Partial | RRF hybrid verified; cross-encoder **unverified**; lexical reranker fixture only |
| M7 | Document lifecycle | Done | upload/validate/dedupe/queue/index/failed/reindex/delete; RQ job verified with real Redis in-process |
| M8 | Auth + isolation | Done | JWT, bcrypt, RBAC, membership scoping at retrieval, audit log; 15 tests |
| M9 | Chat UI | Done | verified in a real browser via Playwright smoke |
| M10 | Document UI | Done | same |
| M11 | Evaluation | Partial | runner + UI done; **no eval numbers recorded**: full fixture run did not finish in the sandbox; no bge/real-reranker numbers |
| M12 | CUAD | Not done | Zenodo blocked in the build environment |
| M13 | Hardening / CI / observability | Partial | CI workflow written (unrun), structured audit log. No rate limiting, k6, Playwright test suite (smoke script only), metrics endpoint |
| M14 | Final release | Partial | zip + git history prepared; **not pushed** (needs owner approval) |

## Next actions for the owner (in order)
1. Push to GitHub (README -> "Publish to GitHub"); confirm Actions go green.
2. On a machine with Hugging Face access: `uv sync --extra bge --extra rerank`, run `make eval` with `EMBEDDER=bge RERANKER=cross-encoder`, commit the resulting `docs/eval/*` files.
3. Run `docker compose up` and fix whatever the first real container run reveals (never executed).
4. Connect Ollama or another approved LLM and measure answer quality (not implemented yet: only retrieval is evaluated).
5. CUAD ingestion; Playwright suite; k6; rate limiting.

## Environment constraints seen while building
Allowed: PyPI, npm, raw.githubusercontent.com. Blocked: huggingface.co, hf-mirror.com, zenodo.org, Maven Central. No Docker daemon, no Ollama.
