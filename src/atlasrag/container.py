"""Wires settings -> engine, vector store, retriever, LLM. One instance per process."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .db.models import Base
from .db.session import make_engine, make_session_factory
from .embeddings.base import Embedder, get_embedder
from .llm.base import LLM, get_llm
from .rag.pipeline import RagService
from .retrieval.rerank import get_reranker
from .retrieval.service import Retriever
from .retrieval.store import VectorStore, make_client


@dataclass
class Container:
    settings: Settings
    engine: Engine
    sf: sessionmaker[Session]
    embedder: Embedder
    store: VectorStore
    retriever: Retriever
    llm: LLM
    rag: RagService


def build_container(s: Settings, *, create_tables: bool = False) -> Container:
    engine = make_engine(s.database_url)
    if create_tables:
        Base.metadata.create_all(engine)
    emb = get_embedder(s.embedder, s.embedding_model)
    store = VectorStore(make_client(s.qdrant_url), s.qdrant_collection, emb)
    retriever = Retriever(store, get_reranker(s.reranker, s.reranker_model))
    llm = get_llm(s.llm_provider, ollama_url=s.ollama_url, ollama_model=s.ollama_model,
                  allow_external=s.allow_external_llm, openai_key=s.openai_api_key,
                  openai_base=s.openai_base_url, openai_model=s.openai_model)
    return Container(s, engine, make_session_factory(engine), emb, store, retriever, llm,
                     RagService(retriever, llm, s.min_answer_score))
