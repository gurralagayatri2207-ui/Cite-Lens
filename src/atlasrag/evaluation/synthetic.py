"""Generate a small, isolated PDF corpus and separate page/fact labels."""

import json
import statistics
import time
from pathlib import Path

import pymupdf

from ..ingestion.chunker import chunk_document
from ..ingestion.parser import PyMuPDFParser
from ..llm.base import ExtractiveLLM
from ..rag.pipeline import RagService
from ..retrieval.service import Retriever
from .metrics import aggregate, precision_at_k, recall_at_k, reciprocal_rank

ROOT = Path("data/benchmarks/synthetic-v2")


def generate():
    ROOT.mkdir(parents=True, exist_ok=True)
    labels = []
    paths = []
    for name, city, days, price in [
        ("Aster", "Oslo", 14, 380),
        ("Birch", "Dublin", 30, 480),
        ("Cedar", "Kyoto", 60, 990),
        ("Delta", "Lima", 45, 810),
    ]:
        path = ROOT / f"{name}.pdf"
        paths.append(path)
        with pymupdf.open() as pdf:
            for sentence in [
                f"The {name} warehouse is located in {city}.",
                f"The {name} refund window is {days} days.",
                f"The {name} annual subscription costs {price} dollars.",
                f"{name} city depot staff should contact the facilities office.",
                f"The city council approved the {name} depot repairs.",
                f"{name} warehouse maintenance and refund inquiries go to the service desk.",
            ]:
                pdf.new_page().insert_text((40, 60), sentence)
            path.write_bytes(pdf.tobytes(no_new_id=True))
        for page, question, fact in [
            (1, f"Where is the {name} warehouse?", city),
            (2, f"How many days is the {name} refund window?", str(days)),
            (3, f"What is the {name} annual subscription price?", str(price)),
            (1, f"Which city houses the {name} depot?", city),
            (0, f"Who is the {name} chief scientist?", None),
        ]:
            labels.append(dict(question=question, document=path.name, page=page, fact=fact))
    annotations = ROOT / "labels.jsonl"
    annotations.write_text("".join(json.dumps(row) + "\n" for row in labels))
    return paths, annotations


def evaluate(retriever: Retriever):
    paths, labels = generate()
    corpus = {}
    for path in paths:
        chunks = chunk_document(PyMuPDFParser().parse(path), path.stem)
        for chunk in chunks:
            corpus[chunk.chunk_id] = (path.name, chunk.page, chunk.text)
        retriever.store.upsert_chunks(
            chunks, document_id=path.stem, collection_id="synthetic", document_name=path.name
        )
    qa = RagService(retriever, ExtractiveLLM(), 0.5)
    modes = {}
    for label, mode, rerank in [
        ("sparse", "sparse", False),
        ("dense", "dense", False),
        ("hybrid", "hybrid", False),
        ("hybrid_rerank", "hybrid", True),
    ]:
        if rerank and not retriever.reranker:
            continue
        retrieval = []
        correct = []
        citations = []
        grounded = []
        latency = []
        declined = []
        for line in labels.read_text().splitlines():
            row = json.loads(line)
            start = time.perf_counter()
            a = qa.answer(
                row["question"], collection_ids=["synthetic"], mode=mode, rerank=rerank, top_k=3
            )
            latency.append((time.perf_counter() - start) * 1000)
            if row["fact"] is None:
                declined.append(a.abstained)
                continue
            gold = {(row["document"], row["page"])}
            ranked = [(h.document_name, h.page) for h in a.retrieved]
            retrieval.append(
                {
                    "recall@3": recall_at_k(ranked, gold, 3),
                    "precision@3": precision_at_k(ranked, gold, 3),
                    "mrr@3": reciprocal_rank(ranked, gold),
                }
            )
            correct.append(not a.abstained and row["fact"] in a.text.replace(".", "").split())
            for c in a.citations:
                citations.append((c.document_name, c.page) in gold)
            if not a.abstained:
                grounded.append(
                    bool(a.citations)
                    and all(
                        corpus.get(c.chunk_id) == (c.document_name, c.page, c.quote)
                        for c in a.citations
                    )
                    and a.text == " ".join(f"{c.quote} [{c.marker}]" for c in a.citations)
                )
        modes[label] = {
            **aggregate(retrieval),
            "fact_accuracy": statistics.mean(correct),
            "unsupported_abstention": statistics.mean(declined),
            "citation_count": len(citations),
            "citation_page_precision": statistics.mean(citations) if citations else None,
            "answered": len(grounded),
            "verbatim_groundedness": statistics.mean(grounded) if grounded else None,
            "p50_ms": round(statistics.median(latency), 2),
            "mean_ms": round(statistics.mean(latency), 2),
        }
    return {
        "dataset": "synthetic-v2",
        "pages": len(corpus),
        "supported": len(correct),
        "unsupported": len(declined),
        "embedder": retriever.store.embedder.name,
        "reranker": getattr(retriever.reranker, "name", None),
        "generator": qa.llm.name,
        "modes": modes,
    }
