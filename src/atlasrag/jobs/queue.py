from __future__ import annotations

from redis import Redis
from rq import Queue

from ..config import Settings


def get_queue(s: Settings) -> Queue:
    return Queue("ingestion", connection=Redis.from_url(s.redis_url, socket_connect_timeout=3, socket_timeout=5))


def enqueue_ingest(s: Settings, document_id: str) -> str:
    job = get_queue(s).enqueue("atlasrag.jobs.tasks.ingest_task", document_id, job_timeout=3600,
                               retry=None)
    return str(job.id)
