from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from ..auth.security import hash_password
from ..config import Settings, get_settings
from ..container import Container, build_container
from ..db.models import Role, User
from .routes import api

DEMO = [
    ("admin@atlasrag.local", "Demo Admin", Role.ADMIN),
    ("analyst@atlasrag.local", "Demo Analyst", Role.ANALYST),
    ("viewer@atlasrag.local", "Demo Viewer", Role.VIEWER),
]
DEMO_PASSWORD = "atlasrag-demo-1"


def seed_demo_users(c: Container) -> None:
    """DEVELOPMENT ONLY. Refused unless ATLAS_ENV=development and ATLAS_SEED_DEMO_USERS=true."""
    with c.sf() as s:
        for email, name, role in DEMO:
            if not s.scalar(select(User).where(User.email == email)):
                s.add(User(email=email, name=name, role=role, password_hash=hash_password(DEMO_PASSWORD)))
        s.commit()


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    s = settings or get_settings()
    if s.env != "development" and s.jwt_secret.startswith("dev-only"):
        raise RuntimeError("ATLAS_JWT_SECRET must be set outside development")

    if s.queue_mode == "rq" and (s.qdrant_url == "memory" or s.qdrant_url.startswith("path:")):
        raise RuntimeError("queue_mode=rq needs a Qdrant server (ATLAS_QDRANT_URL=http://...): "
                           "embedded Qdrant can only be opened by one process")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.container = container or build_container(s, create_tables=(s.env == "development"))
        if s.seed_demo_users and s.env == "development":
            seed_demo_users(app.state.container)
        try:
            yield
        finally:
            if container is None:
                app.state.container.store.client.close()
                app.state.container.engine.dispose()

    app = FastAPI(title="AtlasRAG", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=[o for o in s.cors_origins.split(",") if o],
                       allow_methods=["*"], allow_headers=["*"], allow_credentials=False)
    from .monitoring import install
    install(app, s)
    app.include_router(api)
    return app


def app_factory() -> FastAPI:
    return create_app()
