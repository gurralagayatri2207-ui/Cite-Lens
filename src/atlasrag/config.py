"""Central configuration. All values come from environment / .env (see .env.example)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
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
    openai_api_key: str | None = Field(default=None, repr=False)
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    queue_mode: str = "inline"  # "inline" (FastAPI background task) | "rq" (Redis + worker)
    parser: str = "pymupdf"  # "pymupdf" | "docling"
    chunk_target_chars: int = 1400
    chunk_overlap_chars: int = 150
    max_upload_mb: int = 100
    min_answer_score: float = Field(default=0.5, ge=0, le=1)  # minimum content term coverage
    trusted_ollama_hosts: str = "localhost,127.0.0.1,::1,host.docker.internal,ollama"
    requests_per_minute: int = Field(default=120, ge=1)
    login_per_minute: int = Field(default=10, ge=1)

    @model_validator(mode="after")
    def validate_runtime(self):
        if (
            not 0 <= self.chunk_overlap_chars <= self.chunk_target_chars // 2
            or not 32 <= self.chunk_target_chars <= 8000
        ):
            raise ValueError("Chunk size must be 32..8000 with at most 50% overlap")
        if self.queue_mode not in {"rq", "inline"} or self.max_upload_mb < 1:
            raise ValueError("Invalid queue mode or upload limit")
        if self.env != "development" and (
            self.seed_demo_users
            or len(self.jwt_secret.strip()) < 32
            or self.jwt_secret.startswith("dev-only")
        ):
            raise ValueError("Disable demo users and set a strong ATLAS_JWT_SECRET")
        if self.llm_provider == "ollama" and not self.allow_external_llm:
            from urllib.parse import urlparse

            if urlparse(self.ollama_url).hostname not in self.trusted_ollama_hosts.split(","):
                raise ValueError("Only trusted local Ollama servers are enabled")
        return self

    jwt_secret: str = Field(repr=False, default="dev-only-change-me-please-32-bytes-min!!")
    jwt_ttl_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    seed_demo_users: bool = False  # development only; never enable in a real deployment


@lru_cache
def get_settings() -> Settings:
    return Settings()
