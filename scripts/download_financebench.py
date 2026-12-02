#!/usr/bin/env python
"""Download FinanceBench questions + PDFs and write a SHA-256 manifest.

  uv run python scripts/download_financebench.py --limit 10      # a few docs
  uv run python scripts/download_financebench.py --all           # all 84 PDFs (~hundreds of MB)
  uv run python scripts/download_financebench.py --docs 3M_2018_10K,AMCOR_2020_10K

Raw data goes to data/benchmarks/financebench/ (git-ignored). Licence: CC BY-NC 4.0.
Missing documents are reported, never silently skipped.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

from atlasrag.bench import financebench as fb

ROOT = Path("data/benchmarks/financebench")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="download first N documents")
    ap.add_argument("--docs", default="", help="comma separated doc_names")
    ap.add_argument("--root", type=Path, default=ROOT)
    a = ap.parse_args()
    root: Path = a.root
    root.mkdir(parents=True, exist_ok=True)
    status: dict[str, str] = {}
    with httpx.Client() as client:
        jl = root / "financebench_open_source.jsonl"
        if not jl.exists():
            ok, msg = fb.download(fb.JSONL_URL, jl, client)
            if not ok:
                print(f"FATAL: cannot download questions: {msg}", file=sys.stderr)
                return 2
        qs = fb.load_questions(jl)
        names = sorted({q.doc_name for q in qs})
        if a.docs:
            names = [n for n in a.docs.split(",") if n]
        elif not a.all:
            names = names[: a.limit or 5]
        for n in names:
            dest = root / "pdfs" / f"{n}.pdf"
            if dest.exists():
                status[n] = "ok"
                continue
            ok, msg = fb.download(fb.PDF_URL.format(doc=n), dest, client)
            status[n] = "ok" if ok else msg
            print(f"{'OK  ' if ok else 'MISS'} {n} {'' if ok else msg}")
    manifest = fb.build_manifest(root, qs, status)
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"questions={manifest['questions']} docs expected={manifest['documents_expected']} "
          f"present={manifest['documents_present']} missing={len(manifest['documents_missing'])}")
    print(f"manifest: {root / 'manifest.json'}   licence: {fb.LICENSE} (non-commercial)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
