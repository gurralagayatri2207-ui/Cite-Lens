from __future__ import annotations

import os

import pymupdf
import pytest
from fastapi.testclient import TestClient

from atlasrag.api.app import DEMO_PASSWORD, create_app, seed_demo_users
from atlasrag.config import Settings
from atlasrag.container import build_container


def make_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(40, 40, 550, 800), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture
def client(tmp_path):
    # set ATLAS_TEST_DATABASE_URL to run the whole suite against PostgreSQL
    db_url = os.environ.get("ATLAS_TEST_DATABASE_URL", f"sqlite:///{tmp_path}/t.db")
    s = Settings(env="development", database_url=db_url, qdrant_url="memory",
                 upload_dir=tmp_path / "up", seed_demo_users=True, queue_mode="inline",
                 llm_provider="extractive", embedder="hashing",reranker="none")
    c = build_container(s)
    from atlasrag.db.models import Base

    Base.metadata.drop_all(c.engine)
    Base.metadata.create_all(c.engine)
    seed_demo_users(c)
    with TestClient(create_app(s, c)) as tc:
        tc.container = c  # type: ignore[attr-defined]
        yield tc
    c.store.client.close()
    c.engine.dispose()


def login(client: TestClient, who: str) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": f"{who}@atlasrag.local", "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
