from __future__ import annotations

from .rerank import Reranker
from .store import Hit, VectorStore


class Retriever:
    def __init__(self, store: VectorStore, reranker: Reranker | None = None) -> None:
        self.store, self.reranker = store, reranker

    def retrieve(
        self, query: str, *, collection_ids: list[str], top_k: int = 5,
        mode: str = "hybrid", rerank: bool = False, document_id: str | None = None,
    ) -> list[Hit]:
        fetch = max(top_k * 4, 20) if (rerank and self.reranker) else top_k
        hits = self.store.search(query, mode=mode, limit=fetch, collection_ids=collection_ids,
                                 document_id=document_id)
        if rerank and self.reranker:
            hits = self.reranker.rerank(query, hits, top_k)
        return hits[:top_k]
