from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: str
    email: str
    name: str
    role: str
    is_active: bool


class UserCreate(BaseModel):
    email: EmailStr
    name: str = ""
    password: str = Field(min_length=10)
    role: str = "VIEWER"

    @field_validator("password")
    @classmethod
    def password_size(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password exceeds 72 bytes")
        return value


class UserPatch(BaseModel):
    role: str | None = None
    is_active: bool | None = None
    name: str | None = None


class CollectionIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = ""


class CollectionOut(ORM):
    id: str
    name: str
    description: str
    created_at: datetime
    document_count: int = 0


class MembersIn(BaseModel):
    user_ids: list[str]


class DocumentOut(ORM):
    id: str
    collection_id: str
    filename: str
    sha256: str
    size_bytes: int
    status: str
    error: str | None
    page_count: int
    chunk_count: int
    version: int
    parser: str | None
    embedder: str | None
    created_at: datetime
    updated_at: datetime


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    collection_ids: list[str] | None = None
    conversation_id: str | None = None
    mode: str = "hybrid"
    top_k: int = Field(default=5, ge=1, le=20)
    rerank: bool = False


class CitationOut(BaseModel):
    marker: int
    chunk_id: str
    document_id: str
    document_name: str
    page: int
    quote: str
    section: str | None = None


class ChatOut(BaseModel):
    conversation_id: str
    message_id: str
    answer: str
    abstained: bool
    reason: str | None
    citations: list[CitationOut]
    latency_ms: int
    llm: str
    warnings: list[str] = []


class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    collection_ids: list[str] | None = None
    mode: str = "hybrid"
    top_k: int = Field(default=10, ge=1, le=50)
    rerank: bool = False


class HitOut(BaseModel):
    chunk_id: str
    score: float
    document_id: str
    document_name: str
    page: int
    section: str | None
    text: str


class EvalIn(BaseModel):
    collection_id: str
    modes: list[Literal["dense", "sparse", "hybrid", "hybrid_rerank"]] = Field(default=["dense", "sparse", "hybrid", "hybrid_rerank"], min_length=1,max_length=4)
    max_questions: int = Field(default=150, ge=1, le=1000)
    benchmark: Literal["financebench"] = "financebench"


class EvalOut(ORM):
    id: str
    status: str
    config: dict[str, Any]
    metrics: dict[str, Any]
    notes: str
    created_at: datetime
