from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

import numpy as np

_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class Embedder(Protocol):
    name: str
    dim: int
    semantic: bool  # False => lexical fixture, results must not be reported as semantic quality

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """Deterministic feature-hashing embedder (unigrams + bigrams, sublinear tf, L2 norm).

    FIXTURE / OFFLINE ONLY. It captures lexical overlap, not semantics. It exists so the whole
    pipeline can be exercised and tested without downloading model weights. Evaluation
    reports always record the embedder name so these numbers are never confused with bge.
    """

    name = "hashing-v1"
    semantic = False

    def __init__(self, dim: int = 768) -> None:
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        toks = tokenize(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
        v = np.zeros(self.dim, dtype=np.float32)
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            sign = 1.0 if (h >> 63) & 1 else -1.0
            v[h % self.dim] += sign
        v = np.sign(v) * np.log1p(np.abs(v))
        n = float(np.linalg.norm(v))
        if n == 0 or math.isnan(n):
            return v.tolist()
        return (v / n).tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)


class BgeEmbedder:
    """BAAI/bge-small-en-v1.5 via sentence-transformers.

    UNVERIFIED in the build environment (Hugging Face blocked). `uv sync --extra bge`.
    """

    semantic = True
    QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5") -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("bge embedder needs: uv sync --extra bge") from exc
        self.name = model
        self._m = SentenceTransformer(model)
        self.dim = int(self._m.get_sentence_embedding_dimension() or 384)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._m.encode(texts, normalize_embeddings=True, batch_size=32).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self._m.encode(self.QUERY_PREFIX + text, normalize_embeddings=True).tolist()


def get_embedder(kind: str, model: str = "BAAI/bge-small-en-v1.5") -> Embedder:
    if kind == "onnx":
        from .onnx import CpuEmbedder
        return CpuEmbedder()
    if kind == "hashing":
        return HashingEmbedder()
    if kind == "bge":
        return BgeEmbedder(model)
    raise ValueError(f"unknown embedder: {kind}")
