"""Central configuration. All values come from environment / .env (see .env.example)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ATLAS_", extra="ignore")

    env: str = "development"
    database_url: str = "sqlite:///./data/atlasrag.db"
    redis_url: str = "redis://localhost:6379/0"
    # "memory" | "path:<dir>" | "http://host:6333"
    qdrant_url: str = "path:./data/qdrant"
    qdrant_collection: str = "atlasrag_chunks"
    upload_dir: Path = Path("./data/uploads")

    # embeddings: "hashing" (offline fixture, NOT semantic) | "bge" (BAAI/bge-small-en-v1.5)
    embedder: str = "hashing"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker: str = "none"  # "none" | "cross-encoder"
    reranker_model: str = "BAAI/bge-reranker-base"

    # LLM: "extractive" (no LLM, offline) | "ollama" | "openai"
    llm_provider: str = "extractive"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    # External providers are OFF unless explicitly enabled: uploaded documents are never
    # sent to a third party by default.
    allow_external_llm: bool = False
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    queue_mode: str = "inline"  # "inline" (FastAPI background task) | "rq" (Redis + worker)
    parser: str = "pymupdf"  # "pymupdf" | "docling"
    chunk_target_chars: int = 1400
    chunk_overlap_chars: int = 150
    max_upload_mb: int = 100
    min_answer_score: float = 0.05  # abstain if best retrieval score below this

    jwt_secret: str = Field(default="dev-only-change-me-please-32-bytes-min!!")
    jwt_ttl_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    seed_demo_users: bool = False  # development only; never enable in a real deployment


@lru_cache
def get_settings() -> Settings:
    return Settings()
