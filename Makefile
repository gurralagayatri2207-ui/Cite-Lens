.PHONY: setup infra api worker web test lint typecheck fe-test fe-build check data eval clean-data
setup:            ## install backend + frontend deps
	uv sync && cd frontend && npm ci
infra:            ## postgres + qdrant + redis (needs Docker)
	docker compose up -d postgres qdrant redis
migrate:
	uv run alembic upgrade head
api:              ## dev API on :8000 (demo users on, SQLite, embedded Qdrant)
	ATLAS_SEED_DEMO_USERS=true uv run uvicorn atlasrag.api.app:app_factory --factory --reload --port 8000
worker:
	uv run python -m atlasrag.jobs.tasks
web:
	cd frontend && npm run dev
test:
	uv run pytest
lint:
	uv run ruff check .
typecheck:
	uv run mypy
fe-test:
	cd frontend && npm test
fe-build:
	cd frontend && npm run build
check: lint typecheck test fe-test fe-build   ## everything CI runs
data:             ## download FinanceBench questions + all PDFs (CC BY-NC 4.0)
	uv run python scripts/download_financebench.py --all
eval:             ## offline fixture eval; use EMBEDDER=bge when HuggingFace is reachable
	uv run python scripts/run_eval.py --embedder $${EMBEDDER:-hashing} --reranker $${RERANKER:-lexical}
