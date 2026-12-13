"""Bounded, per-process fixed windows and content-free request telemetry."""

import json
import logging
import os
import uuid
from functools import lru_cache
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry import trace

from ..config import Settings

log = logging.getLogger("uvicorn.error")


@lru_cache(maxsize=1)
def configure_tracing() -> None:
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider()
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(provider)


def install(app: FastAPI, settings: Settings) -> None:
    configure_tracing()
    counts: dict[tuple[str, bool], int] = {}
    window = -1

    @app.middleware("http")
    async def observe(request: Request, call_next):
        nonlocal window
        start = monotonic()
        minute = int(start // 60)
        if minute != window:
            counts.clear()
            window = minute
        login = request.url.path.rstrip("/") == "/api/v1/auth/login"
        key = (request.client.host if request.client else "unknown", login)
        limit = settings.login_per_minute if login else settings.requests_per_minute
        request_id = uuid.uuid4().hex
        status = 500
        with trace.get_tracer(__name__).start_as_current_span(
            "http.request", record_exception=False, set_status_on_exception=False
        ) as span:
            try:
                if len(counts) >= 10000 and key not in counts or counts.get(key, 0) >= limit:
                    response = JSONResponse(
                        {"detail": "Too many requests"},
                        429,
                        headers={"Retry-After": str(60 - int(start) % 60)},
                    )
                elif (
                    int(request.headers.get("content-length", "0") or 0)
                    > (settings.max_upload_mb + 1) * 1024**2
                ):
                    response = JSONResponse({"detail": "Request too large"}, 413)
                else:
                    counts[key] = counts.get(key, 0) + 1
                    response = await call_next(request)
                status = response.status_code
                response.headers["X-Request-ID"] = request_id
                return response
            finally:
                route = getattr(request.scope.get("route"), "path", "unknown")
                span.set_attributes(
                    {
                        "http.route": route,
                        "http.response.status_code": status,
                        "request.id": request_id,
                    }
                )
                log.info(
                    json.dumps(
                        dict(
                            request_id=request_id,
                            route=route,
                            status=status,
                            duration_ms=round((monotonic() - start) * 1000, 2),
                        )
                    )
                )
