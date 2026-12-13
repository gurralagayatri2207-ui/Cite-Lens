"""Needs a Redis: ATLAS_TEST_REDIS_URL=redis://localhost:6390/0 uv run pytest -m integration"""
import os

import pytest

from conftest import make_pdf

pytestmark = pytest.mark.integration
REDIS = os.environ.get("ATLAS_TEST_REDIS_URL")


@pytest.mark.skipif(not REDIS, reason="ATLAS_TEST_REDIS_URL not set")
def test_rq_job_indexes_document(tmp_path, monkeypatch):
    from redis import Redis
    from rq import Queue, SimpleWorker

    from atlasrag.config import get_settings
    from atlasrag.db.models import Base, Collection, DocStatus, Document
    from atlasrag.jobs import tasks
    from atlasrag.jobs.queue import enqueue_ingest

    monkeypatch.setenv("ATLAS_DATABASE_URL", os.getenv("ATLAS_TEST_DATABASE_URL",f"sqlite:///{tmp_path}/q.db"))
    monkeypatch.setenv("ATLAS_EMBEDDER", os.getenv("ATLAS_TEST_EMBEDDER","hashing"))
    monkeypatch.setenv("ATLAS_RERANKER","none")
    monkeypatch.setenv("ATLAS_LLM_PROVIDER","extractive")
    monkeypatch.setenv("ATLAS_QDRANT_URL", os.getenv("ATLAS_TEST_QDRANT_URL",f"path:{tmp_path}/qd"))
    monkeypatch.setenv("ATLAS_REDIS_URL", REDIS)
    get_settings.cache_clear()
    tasks._c = None
    s = get_settings()
    from atlasrag.db.session import make_engine, make_session_factory

    eng = make_engine(s.database_url)
    Base.metadata.create_all(eng)
    pdf = tmp_path / "d.pdf"
    pdf.write_bytes(make_pdf(["Quarterly revenue was 12 million dollars in the first quarter."]))
    with make_session_factory(eng)() as db:
        col = Collection(name=tmp_path.name + str(os.getpid()))
        db.add(col)
        db.flush()
        d = Document(collection_id=col.id, filename="d.pdf", sha256="a" * 64, size_bytes=1,
                     storage_path=str(pdf), status=DocStatus.QUEUED)
        db.add(d)
        db.commit()
        did = d.id
    conn = Redis.from_url(REDIS)
    assert not len(Queue("ingestion",connection=conn))
    enqueue_ingest(s, did)
    SimpleWorker([Queue("ingestion", connection=conn)], connection=conn).work(burst=True)
    with make_session_factory(eng)() as db:
        d2 = db.get(Document, did)
        assert d2.status == DocStatus.INDEXED, d2.error
        assert d2.chunk_count >= 1
        hits = tasks._c.retriever.retrieve("Quarterly revenue",collection_ids=[d2.collection_id])
        assert hits[0].document_id == did and hits[0].page == 1
    tasks._c.store.client.close()
    tasks._c.engine.dispose()
    eng.dispose()
    get_settings.cache_clear()
    tasks._c = None
