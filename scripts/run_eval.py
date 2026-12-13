#!/usr/bin/env python
"""Index the downloaded FinanceBench PDFs and measure retrieval quality. Writes JSON + Markdown.

  uv run python scripts/run_eval.py --embedder hashing --reranker lexical     # offline fixture
  uv run python scripts/run_eval.py --embedder bge --reranker cross-encoder   # real (needs HF access)

Numbers are only ever produced by this script from a real run; nothing is hard-coded.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from atlasrag.bench.financebench import sha256_file
from atlasrag.embeddings.base import get_embedder
from atlasrag.evaluation.runner import run_retrieval_eval
from atlasrag.ingestion.chunker import chunk_document
from atlasrag.ingestion.parser import get_parser
from atlasrag.retrieval.rerank import get_reranker
from atlasrag.retrieval.service import Retriever
from atlasrag.retrieval.store import VectorStore, make_client

ROOT = Path("data/benchmarks/financebench")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedder", default="hashing")
    ap.add_argument("--reranker", default="none")
    ap.add_argument("--parser", default="pymupdf")
    ap.add_argument("--max-docs", type=int, default=0)
    ap.add_argument("--out", type=Path, default=Path("docs/eval"))
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()

    emb = get_embedder(a.embedder)
    store = VectorStore(make_client("memory"), "eval", emb)
    rr = get_reranker(a.reranker, "BAAI/bge-reranker-base")
    retriever = Retriever(store, rr)
    if a.synthetic:
        from atlasrag.evaluation.synthetic import evaluate
        report = evaluate(retriever)
        a.out.mkdir(parents=True,exist_ok=True)
        rendered = json.dumps(report, indent=2)
        (a.out / f"synthetic_{a.embedder}_{a.reranker}.json").write_text(rendered+"\n")
        print(rendered)
        return 0
    pdfs = sorted((ROOT / "pdfs").glob("*.pdf"))
    if a.max_docs:
        pdfs = pdfs[: a.max_docs]
    parser = get_parser(a.parser)
    t0, chunks_total, pages_total, failed = time.time(), 0, 0, []
    for p in pdfs:
        try:
            parsed = parser.parse(p)
        except Exception as exc:
            failed.append({"doc": p.stem, "error": str(exc)})
            continue
        ch = chunk_document(parsed, p.stem)
        store.upsert_chunks(ch, document_id=p.stem, collection_id="fb", document_name=f"{p.stem}.pdf")
        chunks_total += len(ch)
        pages_total += parsed.page_count
    index_s = time.time() - t0
    indexed = {p.stem for p in pdfs} - {f["doc"] for f in failed}
    res = run_retrieval_eval(retriever, ROOT / "financebench_open_source.jsonl", "fb", indexed,
                             ["dense", "sparse", "hybrid", "hybrid_rerank"], 150, emb.name,
                             getattr(rr, "name", "none") if rr else "none")
    res.update({"generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "embedder_is_semantic": emb.semantic, "parser": a.parser,
                "pages_indexed": pages_total, "chunks_indexed": chunks_total,
                "index_seconds": round(index_s, 1), "parse_failures": failed,
                "jsonl_sha256": sha256_file(ROOT / "financebench_open_source.jsonl")})
    a.out.mkdir(parents=True, exist_ok=True)
    stem = f"financebench_{a.embedder}_{a.reranker}"
    (a.out / f"{stem}.json").write_text(json.dumps(res, indent=2))
    lines = [f"# FinanceBench retrieval eval - embedder `{emb.name}`, reranker `{res['reranker']}`", "",
             f"Generated {res['generated_at']}. Questions evaluated: {res['questions_evaluated']}/"
             f"{res['questions_total']}; documents indexed: {res['documents_indexed']}; "
             f"chunks: {chunks_total}; pages: {pages_total}.", "",
             "> Semantic embedder: **" + ("yes" if emb.semantic else "NO - lexical hashing fixture; "
             "do not read these as bge results") + "**", "", f"Metric: {res['metric_definition']}", "",
             "| mode | recall@3 | recall@5 | recall@10 | MRR | nDCG@10 | p50 ms |", "|---|---|---|---|---|---|---|"]
    for mode, m in res["modes"].items():
        if "status" in m:
            lines.append(f"| {mode} | {m['status']} | | | | | |")
        else:
            lines.append(f"| {mode} | {m['recall@3']} | {m['recall@5']} | {m['recall@10']} | "
                         f"{m['mrr']} | {m['ndcg@10']} | {m['p50_latency_ms']} |")
    (a.out / f"{stem}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
