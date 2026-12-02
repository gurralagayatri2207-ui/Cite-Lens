"""FinanceBench acquisition and loading.

Source: https://github.com/patronus-ai/financebench  (CC BY-NC 4.0 - non-commercial use only).
Questions/answers/evidence are benchmark ANNOTATIONS. They are stored under data/benchmarks/
and are never indexed into the retrieval corpus nor placed into prompts.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import httpx

RAW = "https://raw.githubusercontent.com/patronus-ai/financebench/main"
JSONL_URL = f"{RAW}/data/financebench_open_source.jsonl"
PDF_URL = f"{RAW}/pdfs/{{doc}}.pdf"
LICENSE = "CC BY-NC 4.0"


@dataclass
class FBQuestion:
    id: str
    company: str
    doc_name: str
    question_type: str
    question: str
    answer: str
    evidence_pages: list[tuple[str, int]]  # (doc_name, page as given by dataset)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def load_questions(jsonl: Path) -> list[FBQuestion]:
    out = []
    for line in jsonl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        ev = [(e["doc_name"], int(e["evidence_page_num"])) for e in r.get("evidence", [])]
        out.append(FBQuestion(r["financebench_id"], r["company"], r["doc_name"], r["question_type"],
                              r["question"], r["answer"], ev))
    return out


def download(url: str, dest: Path, client: httpx.Client) -> tuple[bool, str]:
    try:
        r = client.get(url, timeout=120, follow_redirects=True)
    except httpx.HTTPError as exc:
        return False, f"network error: {exc}"
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return True, "ok"


def build_manifest(root: Path, questions: list[FBQuestion], pdf_status: dict[str, str]) -> dict:
    docs = {}
    for name in sorted({q.doc_name for q in questions}):
        p = root / "pdfs" / f"{name}.pdf"
        docs[name] = {
            "status": pdf_status.get(name, "not_attempted"),
            "sha256": sha256_file(p) if p.exists() else None,
            "bytes": p.stat().st_size if p.exists() else None,
            "source": PDF_URL.format(doc=name),
        }
    missing = [k for k, v in docs.items() if v["sha256"] is None]
    return {
        "dataset": "FinanceBench (open source subset)", "license": LICENSE,
        "attribution": "Patronus AI, FinanceBench, https://github.com/patronus-ai/financebench",
        "noncommercial_only": True,
        "questions": len(questions), "documents_expected": len(docs),
        "documents_present": len(docs) - len(missing), "documents_missing": missing,
        "jsonl_sha256": sha256_file(root / "financebench_open_source.jsonl"),
        "documents": docs,
    }
