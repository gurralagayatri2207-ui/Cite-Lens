"""Sparse lexical vectors (BM25-style) for hybrid search, hashed into a fixed index space.

Qdrant applies the IDF modifier server-side, so documents carry term-frequency weights with
BM25 length normalisation and queries carry binary weights.
"""
from __future__ import annotations

import hashlib
from collections import Counter

from .base import tokenize

SPARSE_DIM = 2**20
_STOP = frozenset(
    ["a", "an", "the", "of", "and", "or", "to", "in", "on", "for", "by", "with", "at", "from", "as", "is", "are", "was", "were", "be", "been", "that", "this", "it", "its"]
)


def _idx(tok: str) -> int:
    return int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=4).digest(), "big") % SPARSE_DIM


def encode_document(text: str, avg_len: float = 220.0, k1: float = 1.2, b: float = 0.75):
    toks = [t for t in tokenize(text) if t not in _STOP]
    if not toks:
        return [], []
    tf = Counter(toks)
    norm = k1 * (1 - b + b * len(toks) / avg_len)
    acc: dict[int, float] = {}
    for t, c in tf.items():
        i = _idx(t)
        acc[i] = acc.get(i, 0.0) + c * (k1 + 1) / (c + norm)
    items = sorted(acc.items())
    return [i for i, _ in items], [v for _, v in items]


def encode_query(text: str):
    toks = {t for t in tokenize(text) if t not in _STOP}
    idx = sorted({_idx(t) for t in toks})
    return idx, [1.0] * len(idx)
