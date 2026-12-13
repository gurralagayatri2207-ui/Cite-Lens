"""Ingestion pipeline: file -> parse -> chunk -> embed -> Qdrant + Postgres metadata -> status."""
from __future__ import annotations

import contextlib
import hashlib
import logging
import re
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from ..db.models import DocStatus, Document
from ..retrieval.store import VectorStore
from .chunker import chunk_document
from .parser import ParseError, get_parser

log = logging.getLogger("atlasrag.ingestion")
PDF_MAGIC = b"%PDF-"


class UploadRejected(Exception):
    pass


def safe_filename(name: str) -> str:
    base = Path(name).name
    base = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip(". ") or "document.pdf"
    return base[:200]


def validate_upload(filename: str, content: bytes, max_mb: int) -> None:
    if not filename.lower().endswith(".pdf"):
        raise UploadRejected("only .pdf files are supported")
    if len(content) == 0:
        raise UploadRejected("file is empty")
    if len(content) > max_mb * 1024 * 1024:
        raise UploadRejected(f"file exceeds {max_mb} MB")
    if not content.startswith(PDF_MAGIC):
        raise UploadRejected("file content is not a PDF")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def ingest_document(
    document_id: str, sf: sessionmaker[Session], store: VectorStore, parser_name: str,
    target_chars: int, overlap_chars: int,
) -> None:
    """Idempotent: removes prior vectors for the document before re-indexing."""
    with sf() as s:
        doc = s.get(Document, document_id)
        if doc is None:
            return
        doc.status, doc.error = DocStatus.PROCESSING, None
        s.commit()
        try:
            parsed = get_parser(parser_name).parse(Path(doc.storage_path))
            chunks = chunk_document(parsed, doc.id, doc.version, target_chars, overlap_chars)
            if not chunks:
                raise ParseError("no chunks produced")
            store.delete_document(doc.id)
            n = store.upsert_chunks(chunks, document_id=doc.id, collection_id=doc.collection_id,
                                    document_name=doc.filename, version=doc.version)
            doc.page_count, doc.chunk_count = parsed.page_count, n
            doc.parser, doc.embedder = parsed.parser, store.embedder.name
            doc.status = DocStatus.INDEXED
        except Exception as exc:  # any failure is recorded, never swallowed
            log.error('{"event":"ingest_failed","document_id":"%s","type":"%s"}', document_id, type(exc).__name__)
            with contextlib.suppress(Exception):
                store.delete_document(doc.id)
            doc.status = DocStatus.FAILED
            doc.error = str(exc) if isinstance(exc, ParseError) else "Indexing failed. Check worker logs and retry."
            doc.chunk_count = 0
        s.commit()
