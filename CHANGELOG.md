# Changelog

## Unreleased - 2026-12-13

- Added pinned CPU embeddings and reranking, source selection, conflict warnings and synthetic evaluation.
- Hardened document processing, authorization, secrets, request limits and telemetry.
- Updated chat controls, tests, CI, Compose and setup documentation.


## 0.1.0 - 2026-12-02 (first working release; see PROJECT_PROGRESS.md for what is and is not verified)
### Added
- FastAPI service: auth (JWT, ADMIN/ANALYST/VIEWER), collections with membership-based isolation,
  document upload/list/reindex/delete, retrieval, cited chat, evaluations, admin, health.
- PDF ingestion: validation, SHA-256 dedupe, PyMuPDF parser (Docling adapter, unverified),
  page-bounded structure-aware chunking, status lifecycle UPLOADED/QUEUED/PROCESSING/INDEXED/FAILED.
- Qdrant store with dense + sparse vectors, hybrid RRF fusion, retrieval-time collection filters.
- Citation validation, abstention, prompt-injection neutralisation, Decimal financial helpers.
- LLM providers: extractive offline fallback, Ollama, OpenAI-compatible (opt-in only).
- RQ + Redis worker; inline background mode for single-process development.
- SQLAlchemy 2 models, Alembic migration (verified on PostgreSQL 16 up/down/up).
- FinanceBench downloader with SHA-256 manifest; retrieval evaluation (Recall@3/5/10, MRR, nDCG@10).
- React + TypeScript frontend: Overview, AI Chat, Document Library, Collections, Evaluation,
  Administration, Settings.
- Docker Compose, Dockerfiles, Makefile, GitHub Actions CI.
