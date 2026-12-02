# Datasets and licences

## FinanceBench (implemented)
- Source: https://github.com/patronus-ai/financebench (open-source subset: 150 questions, 84 10-K/10-Q/8-K PDFs).
- Licence: **CC BY-NC 4.0 - non-commercial use only.** Attribution: Patronus AI, FinanceBench.
- Fetch: `uv run python scripts/download_financebench.py --all` (reads from raw.githubusercontent.com).
  Writes `data/benchmarks/financebench/{financebench_open_source.jsonl,pdfs/,manifest.json}` (git-ignored).
- `manifest.json` records the SHA-256 and size of the JSONL and every PDF, the download status of every
  expected document, and `documents_missing`. Missing documents are reported, never skipped silently.
- The benchmark's `answer`, `justification` and `evidence` fields are annotations. They are used only by the
  evaluation runner to compute metrics. They are never indexed and never placed in prompts.
- Page numbers: `evidence_page_num` is **0-indexed** (verified against the PDFs); the runner converts to 1-based.

## CUAD (NOT implemented - blocked in the build environment)
- Source: https://www.atticusprojectai.org/cuad (510 contracts, CC BY 4.0), distributed via Zenodo.
- The build sandbox's network allow-list refused zenodo.org, so CUAD was **not downloaded, parsed or evaluated**.
- To add it: download `CUAD_v1.zip` yourself, unzip to `data/benchmarks/cuad/`, then upload the PDFs into a
  separate collection. A `scripts/download_cuad.py` is intentionally not provided until it has been run
  against the real host.
