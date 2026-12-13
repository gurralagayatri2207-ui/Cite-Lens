"""RQ task + worker entrypoint: `uv run python -m atlasrag.jobs.tasks`."""

from __future__ import annotations

from ..config import get_settings
from ..container import build_container
from ..ingestion.service import ingest_document

_c = None


def ingest_task(document_id: str) -> None:
    global _c
    if _c is None:
        try:
            _c = build_container(get_settings())
        except Exception:
            from ..db.models import DocStatus, Document
            from ..db.session import make_engine, make_session_factory

            engine = make_engine(get_settings().database_url)
            with make_session_factory(engine)() as db:
                doc = db.get(Document, document_id)
                if doc and doc.status == DocStatus.QUEUED:
                    doc.status, doc.error = DocStatus.FAILED, "Worker initialization failed"
                    db.commit()
            engine.dispose()
            raise
    s = _c.settings
    ingest_document(
        document_id, _c.sf, _c.store, s.parser, s.chunk_target_chars, s.chunk_overlap_chars
    )


def main() -> None:
    from redis import Redis
    from rq import Worker

    s = get_settings()
    Worker(["ingestion"], connection=Redis.from_url(s.redis_url)).work()


if __name__ == "__main__":
    main()
