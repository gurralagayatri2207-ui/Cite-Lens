"""Qdrant wrapper: dense + sparse named vectors, payload filters for collection isolation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client import models as m

from ..embeddings import sparse
from ..embeddings.base import Embedder
from ..ingestion.chunker import Chunk

DENSE = "dense"
SPARSE = "sparse"


def make_client(url: str) -> QdrantClient:
    if url == "memory":
        return QdrantClient(":memory:")
    if url.startswith("path:"):
        return QdrantClient(path=url[5:])
    return QdrantClient(url=url)


@dataclass
class Hit:
    chunk_id: str
    score: float
    document_id: str
    collection_id: str
    page: int
    text: str
    section: str | None
    kind: str
    document_name: str = ""
    version: int = 1
    relevance_logit: float | None = None


class VectorStore:
    def __init__(self, client: QdrantClient, name: str, embedder: Embedder) -> None:
        self.client, self.name, self.embedder = client, name, embedder

    def ensure(self) -> None:
        if self.client.collection_exists(self.name):
            vectors = self.client.get_collection(self.name).config.params.vectors
            if not isinstance(vectors, dict) or DENSE not in vectors or vectors[DENSE].size != self.embedder.dim:
                raise ValueError("Embedding dimension mismatch. Use a fresh collection and reindex.")
            return
        self.client.create_collection(
            self.name,
            vectors_config={DENSE: m.VectorParams(size=self.embedder.dim, distance=m.Distance.COSINE)},
            sparse_vectors_config={SPARSE: m.SparseVectorParams(modifier=m.Modifier.IDF)},
        )
        import warnings

        with warnings.catch_warnings():  # embedded Qdrant ignores payload indexes (server uses them)
            warnings.simplefilter("ignore", UserWarning)
            for field in ("collection_id", "document_id"):
                self.client.create_payload_index(self.name, field, m.PayloadSchemaType.KEYWORD)

    def upsert_chunks(
        self, chunks: list[Chunk], *, document_id: str, collection_id: str,
        document_name: str, version: int = 1, batch: int = 64,
    ) -> int:
        self.ensure()
        n = 0
        for i in range(0, len(chunks), batch):
            part = chunks[i : i + batch]
            dense = self.embedder.embed_documents([c.text for c in part])
            points = []
            for c, d in zip(part, dense, strict=True):
                si, sv = sparse.encode_document(c.text)
                points.append(
                    m.PointStruct(
                        id=_uuid(c.chunk_id),
                        vector={DENSE: d, SPARSE: m.SparseVector(indices=si, values=sv)},
                        payload={
                            "chunk_id": c.chunk_id, "document_id": document_id,
                            "collection_id": collection_id, "document_name": document_name,
                            "version": version, "page": c.page, "section": c.section,
                            "kind": c.kind, "text": c.text, "index": c.index,
                        },
                    )
                )
            self.client.upsert(self.name, points)
            n += len(points)
        return n

    def delete_document(self, document_id: str) -> None:
        if not self.client.collection_exists(self.name):
            return
        self.client.delete(
            self.name,
            m.FilterSelector(filter=m.Filter(must=[
                m.FieldCondition(key="document_id", match=m.MatchValue(value=document_id))])),
        )

    def count(self, collection_ids: list[str] | None = None, document_id: str | None = None) -> int:
        if not self.client.collection_exists(self.name):
            return 0
        return self.client.count(
            self.name, count_filter=_filter(collection_ids, document_id), exact=True).count

    def search(
        self, query: str, *, mode: str, limit: int, collection_ids: list[str],
        document_id: str | None = None,
    ) -> list[Hit]:
        """mode: dense | sparse | hybrid. collection_ids is REQUIRED: isolation is enforced here,
        at retrieval time, not only in the API layer. An empty list returns nothing."""
        if not collection_ids or not self.client.collection_exists(self.name):
            return []
        flt = _filter(collection_ids, document_id)
        pre = max(limit * 4, 20)
        dq = self.embedder.embed_query(query) if mode != "sparse" else []
        si, sv = sparse.encode_query(query)
        sparse_q = m.SparseVector(indices=si, values=sv)
        if mode == "dense":
            res = self.client.query_points(self.name, query=dq, using=DENSE, limit=limit,
                                           query_filter=flt, with_payload=True)
        elif mode == "sparse":
            if not si:
                return []
            res = self.client.query_points(self.name, query=sparse_q, using=SPARSE, limit=limit,
                                           query_filter=flt, with_payload=True)
        elif mode == "hybrid":
            prefetch = [m.Prefetch(query=dq, using=DENSE, limit=pre, filter=flt)]
            if si:
                prefetch.append(m.Prefetch(query=sparse_q, using=SPARSE, limit=pre, filter=flt))
            res = self.client.query_points(self.name, prefetch=prefetch,
                                           query=m.FusionQuery(fusion=m.Fusion.RRF),
                                           limit=limit, with_payload=True)
        else:
            raise ValueError(f"unknown mode {mode}")
        return [_hit(p) for p in res.points]


def _uuid(chunk_id: str) -> str:
    h = chunk_id.ljust(32, "0")
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _filter(collection_ids: list[str] | None, document_id: str | None = None) -> m.Filter | None:
    must: list[Any] = []
    if collection_ids is not None:
        must.append(m.FieldCondition(key="collection_id", match=m.MatchAny(any=collection_ids)))
    if document_id:
        must.append(m.FieldCondition(key="document_id", match=m.MatchValue(value=document_id)))
    return m.Filter(must=must) if must else None


def _hit(p: Any) -> Hit:
    pl = p.payload or {}
    return Hit(
        chunk_id=pl.get("chunk_id", ""), score=float(p.score), document_id=pl.get("document_id", ""),
        collection_id=pl.get("collection_id", ""), page=int(pl.get("page", 0)),
        text=pl.get("text", ""), section=pl.get("section"), kind=pl.get("kind", "text"),
        document_name=pl.get("document_name", ""), version=int(pl.get("version", 1)),
    )
