"""Retrieval evaluation against FinanceBench evidence pages. Reports only what is measured.

Gold relevance = (document, page) pairs from the benchmark's evidence annotations
(dataset page numbers are 0-indexed; converted to 1-based to match chunk pages).
Benchmark answers are never given to the retriever or any prompt.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ..bench.financebench import load_questions
from ..retrieval.service import Retriever
from .metrics import Key, aggregate, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank

MODES = {
    "dense": ("dense", False),
    "sparse": ("sparse", False),
    "hybrid": ("hybrid", False),
    "hybrid_rerank": ("hybrid", True),
}


def run_retrieval_eval(
    retriever: Retriever, jsonl: Path, collection_id: str, indexed_docs: set[str],
    modes: list[str], max_questions: int = 150, embedder_name: str = "", reranker_name: str = "none",
) -> dict[str, Any]:
    qs = load_questions(jsonl)
    usable: list = []
    skipped: list = []
    for q in qs:
        need = {d for d, _ in q.evidence_pages} or {q.doc_name}
        (usable if need <= indexed_docs else skipped).append(q)
    usable = usable[:max_questions]
    out: dict[str, Any] = {
        "benchmark": "FinanceBench (open source subset, CC BY-NC 4.0, non-commercial)",
        "metric_definition": "page-level; gold=(doc,evidence_page+1); whole-collection retrieval",
        "embedder": embedder_name, "reranker": reranker_name,
        "questions_total": len(qs), "questions_evaluated": len(usable),
        "questions_skipped_missing_documents": len(skipped),
        "documents_indexed": len(indexed_docs), "modes": {},
    }
    for mode_name in modes:
        if mode_name not in MODES:
            continue
        if mode_name == "hybrid_rerank" and retriever.reranker is None:
            out["modes"][mode_name] = {"status": "skipped: no reranker configured"}
            continue
        if not usable:
            out["modes"][mode_name] = {"status":"skipped: no eligible questions"}
            continue
        mode, rerank = MODES[mode_name]
        per, lat = [], []
        for q in usable:
            gold: set[Key] = {(d, p + 1) for d, p in q.evidence_pages}
            t = time.perf_counter()
            hits = retriever.retrieve(q.question, collection_ids=[collection_id], top_k=10,
                                      mode=mode, rerank=rerank)
            lat.append((time.perf_counter() - t) * 1000)
            ranked: list[Key] = [(h.document_name.removesuffix(".pdf"), h.page) for h in hits]
            per.append({"precision@5": precision_at_k(ranked,gold,5), "recall@3": recall_at_k(ranked, gold, 3), "recall@5": recall_at_k(ranked, gold, 5),
                        "recall@10": recall_at_k(ranked, gold, 10), "mrr": reciprocal_rank(ranked, gold),
                        "ndcg@10": ndcg_at_k(ranked, gold, 10)})
        res: dict[str, Any] = aggregate(per)
        res["p50_latency_ms"] = round(sorted(lat)[len(lat) // 2], 1) if lat else None
        out["modes"][mode_name] = res
    return out
