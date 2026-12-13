from __future__ import annotations

from typing import Protocol

from .store import Hit


class Reranker(Protocol):
    name: str

    def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]: ...


class CrossEncoderReranker:
    """Optional cross-encoder. UNVERIFIED here (model weights need Hugging Face)."""

    def __init__(self, model: str) -> None:
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError("reranker needs: uv sync --extra rerank") from exc
        self.name = model
        self._m = CrossEncoder(model)

    def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]:
        if not hits:
            return hits
        scores = self._m.predict([(query, h.text) for h in hits])
        order = sorted(zip(hits, scores, strict=True), key=lambda x: -float(x[1]))
        out = []
        for h, s in order[:top_k]:
            h.score = float(s)
            out.append(h)
        return out


class LexicalOverlapReranker:
    """Cheap non-neural reranker (query-term coverage) for offline tests. Fixture only."""

    name = "lexical-overlap"

    def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]:
        from ..embeddings.base import tokenize

        q = set(tokenize(query))
        if not q:
            return hits[:top_k]

        def cov(h: Hit) -> float:
            return len(q & set(tokenize(h.text))) / len(q)

        ranked = sorted(hits, key=lambda h: (-cov(h), -h.score))
        for h in ranked:
            h.score = cov(h)
        return ranked[:top_k]


class CpuReranker:
    def __init__(self):
        from ..embeddings.onnx import MINILM, Encoder
        self.model = Encoder(MINILM)
        self.name = self.model.name

    def rerank(self, query: str, hits: list[Hit], top_k: int) -> list[Hit]:
        scores = (float(row[0]) for batch in self.model.predict([(query,h.text) for h in hits]) for row in batch)
        for hit,score in zip(hits,scores,strict=True):
            hit.score = score
            hit.relevance_logit = score
        return sorted(hits,key=lambda h:-h.score)[:top_k]


def get_reranker(kind: str, model: str) -> Reranker | None:
    if kind == "onnx":
        return CpuReranker()
    if kind == "none":
        return None
    if kind == "cross-encoder":
        return CrossEncoderReranker(model)
    if kind == "lexical":
        return LexicalOverlapReranker()
    raise ValueError(f"unknown reranker: {kind}")
