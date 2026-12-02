# AGENTS.md - working rules for contributors and coding agents

- Python 3.11, `uv`. Backend in `src/atlasrag`, tests in `tests/`, frontend in `frontend/`.
- Run `make check` before every commit (ruff, mypy, pytest, vitest, vite build).
- Never claim work is done without running it. Mark anything unverified as such in
  PROJECT_PROGRESS.md and the README.
- Never invent benchmark numbers. Evaluation numbers come only from `scripts/run_eval.py`
  or `POST /api/v1/evaluations`, and always record the embedder name.
- Benchmark questions/answers/evidence stay in `data/benchmarks/` (git-ignored). They are never
  indexed into the retrieval corpus and never placed in prompts.
- Collection isolation is enforced in `VectorStore.search` (mandatory `collection_ids` filter) and
  in the API (`accessible_collection_ids`). Do not add retrieval paths that bypass either.
- No external LLM call unless `ATLAS_ALLOW_EXTERNAL_LLM=true`.
- Do not destroy user files, databases or Docker volumes without explicit approval.
- Do not push, deploy or expose the service without the owner's approval.
- Demo accounts are development-only (`ATLAS_SEED_DEMO_USERS`, refused when `ATLAS_ENV != development`).
- Update CHANGELOG.md and PROJECT_PROGRESS.md with every milestone.
