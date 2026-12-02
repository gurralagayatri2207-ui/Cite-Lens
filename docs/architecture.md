# Architecture notes

## Request paths
**Ingestion**: `POST /collections/{id}/documents` validates (ext, size, `%PDF-`), hashes (SHA-256, per-collection unique), writes the
file under a server-generated name, inserts `documents` row (`UPLOADED`), dispatches (`QUEUED`): either a FastAPI background task
(`inline`) or an RQ job on Redis (`rq`). The task sets `PROCESSING`, parses, chunks (deterministic ids = sha256(doc:version:index)),
embeds in batches of 64, upserts to Qdrant, then sets `INDEXED` (page/chunk counts, parser, embedder) or `FAILED` (error text).
Failure removes any partial vectors.

**Question answering**: auth -> resolve accessible collections -> `Retriever` (dense | sparse | hybrid RRF, optional rerank) with a
mandatory `collection_id` filter -> prompt of numbered untrusted sources -> LLM -> `validate_citations` (markers must map to retrieved
chunks) -> persist (messages + citations JSON) or abstain.

## Key decisions
- **Chunks never span pages**: every citation is an exact page. Cost: facts split across a page break are in two chunks.
- **Sparse vectors are hashed BM25-style** (2^20 buckets, Qdrant IDF modifier), avoiding a vocabulary store. Collisions are possible but rare.
- **Embedded Qdrant for dev, server for real use**: embedded mode is single-process and filters in Python.
- **Fixture components are labelled** (`semantic=False`) and surfaced in `/health/ready`, Settings and every evaluation record.
- **404 not 403** for foreign collections/documents to avoid leaking existence.
- **Citations validated, not trusted**: uncited LLM output becomes an abstention.
