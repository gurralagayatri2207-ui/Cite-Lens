from __future__ import annotations

from collections.abc import Callable

from opentelemetry import trace

from .rerank import Reranker
from .store import Hit, VectorStore


class Retriever:
    def __init__(self, store: VectorStore, reranker: Reranker | None = None) -> None:
        self.visible: Callable[[list[Hit]], list[Hit]] | None = None
        self.store, self.reranker = store, reranker

    def retrieve(
        self,
        query: str,
        *,
        collection_ids: list[str],
        top_k: int = 5,
        mode: str = "hybrid",
        rerank: bool = False,
        document_id: str | None = None,
    ) -> list[Hit]:
        fetch = max(top_k * 4, 20) if (rerank and self.reranker) else top_k
        with trace.get_tracer(__name__).start_as_current_span(
            "retrieval", record_exception=False, set_status_on_exception=False
        ):
            hits = self.store.search(
                query,
                mode=mode,
                limit=fetch,
                collection_ids=collection_ids,
                document_id=document_id,
            )
        if self.visible:
            hits = self.visible(hits)
        if rerank and self.reranker:
            with trace.get_tracer(__name__).start_as_current_span(
                "rerank", record_exception=False, set_status_on_exception=False
            ):
                hits = self.reranker.rerank(query, hits, top_k)
        return hits[:top_k]
