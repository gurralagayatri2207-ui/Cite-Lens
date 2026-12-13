"""PDF parsing behind an interface. Every parser yields per-page text with provenance."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class ParsedBlock:
    kind: str  # "heading" | "paragraph" | "table"
    text: str
    page: int  # 1-based


@dataclass
class ParsedPage:
    number: int  # 1-based
    text: str
    blocks: list[ParsedBlock] = field(default_factory=list)


@dataclass
class ParsedDocument:
    pages: list[ParsedPage]
    parser: str

    @property
    def page_count(self) -> int:
        return len(self.pages)


class DocumentParser(Protocol):
    name: str

    def parse(self, path: Path) -> ParsedDocument: ...


class ParseError(Exception):
    pass


def _looks_like_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 90 or s.endswith((".", ",", ";")):
        return False
    letters = [c for c in s if c.isalpha()]
    if len(letters) < 4:
        return False
    upper_ratio = sum(c.isupper() for c in letters) / len(letters)
    return upper_ratio > 0.8 or s.lower().startswith(("item ", "note ", "part "))


class PyMuPDFParser:
    """Fast text-layer parser. Not layout-aware like Docling, but dependency-light."""

    name = "pymupdf"

    def parse(self, path: Path) -> ParsedDocument:
        import pymupdf

        try:
            doc = pymupdf.open(str(path))
        except Exception as exc:  # corrupt / not a pdf
            raise ParseError("cannot open PDF") from exc
        pages: list[ParsedPage] = []
        with doc:
            if not doc.is_pdf or doc.needs_pass:
                raise ParseError("Expected an unencrypted PDF")
            if doc.page_count > 3000:
                raise ParseError("PDF exceeds 3000 pages")
            extracted = 0
            if doc.page_count == 0:
                raise ParseError("PDF has no pages")
            for i in range(1, doc.page_count + 1):
                text = doc[i - 1].get_text("text") or ""
                extracted += len(text)
                if extracted > 10_000_000:
                    raise ParseError("Extracted text exceeds 10 million characters")
                blocks = _blocks_from_text(text, i)
                pages.append(ParsedPage(number=i, text=text, blocks=blocks))
        if not any(p.text.strip() for p in pages):
            raise ParseError("no extractable text (scanned PDF? OCR is not enabled)")
        return ParsedDocument(pages=pages, parser=self.name)


def _blocks_from_text(text: str, page: int) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            joined = " ".join(x.strip() for x in buf if x.strip())
            if joined:
                numeric = sum(c.isdigit() for c in joined) / max(len(joined), 1)
                kind = "table" if numeric > 0.3 else "paragraph"
                blocks.append(ParsedBlock(kind, joined, page))
            buf.clear()

    for line in text.splitlines():
        if not line.strip():
            flush()
        elif _looks_like_heading(line):
            flush()
            blocks.append(ParsedBlock("heading", line.strip(), page))
        else:
            buf.append(line)
    flush()
    return blocks


class DoclingParser:
    """Docling-based parser (layout/table aware).

    UNVERIFIED in the build environment: Docling downloads model weights from Hugging Face,
    which was blocked there. Install with `uv sync --extra docling` and set ATLAS_PARSER=docling.
    """

    name = "docling"

    def parse(self, path: Path) -> ParsedDocument:
        try:
            from docling.document_converter import DocumentConverter
        except ImportError as exc:
            raise ParseError("docling not installed: uv sync --extra docling") from exc
        result = DocumentConverter().convert(str(path))
        doc = result.document
        by_page: dict[int, list[ParsedBlock]] = {}
        for item, _level in doc.iterate_items():
            text = getattr(item, "text", None)
            if not text and hasattr(item, "export_to_markdown"):
                text = item.export_to_markdown(doc)
            if not text:
                continue
            prov = getattr(item, "prov", None) or []
            if not prov or len({v.page_no for v in prov}) != 1:
                continue
            page = prov[0].page_no
            label = str(getattr(item, "label", "")).lower()
            kind = "heading" if "header" in label or "title" in label else (
                "table" if "table" in label else "paragraph"
            )
            by_page.setdefault(page, []).append(ParsedBlock(kind, text, page))
        if not by_page:
            raise ParseError("docling produced no content")
        pages = [
            ParsedPage(number=n, text="\n".join(b.text for b in bl), blocks=bl)
            for n, bl in sorted(by_page.items())
        ]
        return ParsedDocument(pages=pages, parser=self.name)


def get_parser(name: str) -> DocumentParser:
    if name == "pymupdf":
        return PyMuPDFParser()
    if name == "docling":
        return DoclingParser()
    raise ValueError(f"unknown parser: {name}")
