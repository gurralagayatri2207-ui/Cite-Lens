"""Run a real, loopback-only PDF-to-citation smoke check without writing to application data."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from atlasrag.config import Settings
from atlasrag.container import build_container
from atlasrag.db.models import Collection, Document
from atlasrag.ingestion.service import ingest_document, sha256_bytes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["openai", "ollama"], default="ollama")
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--model", default="llama3.1:8b")
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    with TemporaryDirectory() as directory:
        root = Path(directory)
        settings = Settings(
            _env_file=None,
            env="development",
            database_url=f"sqlite:///{root}/metadata.db",
            qdrant_url="memory",
            embedder="onnx",
            reranker="onnx",
            llm_provider=args.provider,
            ollama_url=base,
            ollama_model=args.model,
            openai_base_url=base + "/v1",
            openai_model=args.model,
            openai_api_key="local-only",
            allow_external_llm=args.provider == "openai",
        )
        c = build_container(settings, create_tables=True)
        try:
            path = root / "sample.pdf"
            with pymupdf.open() as pdf:
                pdf.new_page().insert_text((50, 50), "Annual service agreement.")
                pdf.new_page().insert_text((50, 50), "The warranty lasts 18 months.")
                pdf.save(path)
            with c.sf() as db:
                collection = Collection(name="Smoke")
                db.add(collection)
                db.flush()
                doc = Document(
                    filename=path.name,
                    storage_path=str(path),
                    collection_id=collection.id,
                    sha256=sha256_bytes(path.read_bytes()),
                    size_bytes=path.stat().st_size,
                )
                db.add(doc)
                db.commit()
            ingest_document(doc.id, c.sf, c.store, "pymupdf", 1400, 150)
            answer = c.rag.answer(
                "How many months does the warranty last?",
                collection_ids=[collection.id],
                rerank=True,
            )
            print(answer.llm, answer.text, answer.reason)
            assert not answer.abstained and "18" in answer.text
            assert answer.citations[0].document_id == doc.id and answer.citations[0].page == 2
        finally:
            c.store.client.close()
            c.engine.dispose()


if __name__ == "__main__":
    main()
