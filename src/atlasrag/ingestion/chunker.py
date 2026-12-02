"""Structure-aware chunking. Chunks never cross page boundaries so citations stay exact."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .parser import ParsedDocument


@dataclass
class Chunk:
    index: int
    page: int
    text: str
    section: str | None
    kind: str  # "text" | "table"
    chunk_id: str  # deterministic: sha256(document_id:version:index)[:32]

    @property
    def char_count(self) -> int:
        return len(self.text)


def _split_long(text: str, target: int, overlap: int) -> list[str]:
    if len(text) <= target:
        return [text]
    out: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + target, len(text))
        if end < len(text):
            cut = max(text.rfind(". ", start, end), text.rfind("; ", start, end))
            if cut > start + target // 2:
                end = cut + 1
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [t for t in out if t]


def make_chunk_id(document_id: str, version: int, index: int) -> str:
    return hashlib.sha256(f"{document_id}:{version}:{index}".encode()).hexdigest()[:32]


def chunk_document(
    doc: ParsedDocument,
    document_id: str,
    version: int = 1,
    target_chars: int = 1400,
    overlap_chars: int = 150,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    state: dict[str, str | None] = {"section": None}
    for page in doc.pages:
        buf: list[str] = []
        buf_kind = "text"

        def flush(page_no: int = page.number) -> None:
            nonlocal buf, buf_kind
            if not buf:
                return
            joined = "\n".join(buf).strip()
            buf = []
            kind, buf_kind = buf_kind, "text"
            if len(joined) < 20:
                return
            for piece in _split_long(joined, target_chars, overlap_chars):
                idx = len(chunks)
                chunks.append(
                    Chunk(idx, page_no, piece, state["section"], kind,
                          make_chunk_id(document_id, version, idx))
                )

        for block in page.blocks:
            if block.kind == "heading":
                flush()
                state["section"] = block.text[:200]
                buf.append(block.text)
                continue
            if block.kind == "table":
                # keep tables whole (split only when huge) and apart from prose
                flush()
                buf_kind = "table"
                buf.append(block.text)
                flush()
                continue
            if sum(len(x) for x in buf) + len(block.text) > target_chars:
                flush()
            buf.append(block.text)
        flush()
    return chunks
