"""RQ task + worker entrypoint: `uv run python -m atlasrag.jobs.tasks`."""
from __future__ import annotations

from ..config import get_settings
from ..container import build_container
from ..ingestion.service import ingest_document

_c = None


def ingest_task(document_id: str) -> None:
    global _c
    if _c is None:
        _c = build_container(get_settings())
    s = _c.settings
    ingest_document(document_id, _c.sf, _c.store, s.parser, s.chunk_target_chars, s.chunk_overlap_chars)


def main() -> None:
    from redis import Redis
    from rq import Worker

    s = get_settings()
    Worker(["ingestion"], connection=Redis.from_url(s.redis_url)).work()


if __name__ == "__main__":
    main()
