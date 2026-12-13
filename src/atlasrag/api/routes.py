from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth.security import create_token, hash_password, verify_password
from ..db.models import (
    AuditLog,
    Collection,
    CollectionMember,
    Conversation,
    DocStatus,
    Document,
    EvaluationRun,
    Message,
    Role,
    User,
)
from ..evaluation.runner import run_retrieval_eval
from ..ingestion.service import (
    UploadRejected,
    ingest_document,
    safe_filename,
    sha256_bytes,
    validate_upload,
)
from . import schemas as sc
from .deps import (
    DB,
    Admin,
    C,
    CurrentUser,
    Writer,
    accessible_collection_ids,
    require_collection,
)

api = APIRouter(prefix="/api/v1")
VALID_MODES = {"dense", "sparse", "hybrid"}


def audit(db: Session, user: User | None, action: str, **detail: Any) -> None:
    db.add(AuditLog(user_id=user.id if user else None, action=action, detail=detail))
    db.commit()


# ------------------------------------------------------------------ health
@api.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@api.get("/health/ready", tags=["health"])
def ready(c: C) -> dict[str, Any]:
    checks: dict[str, str] = {}
    try:
        with c.sf() as s:
            s.execute(select(1))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc.__class__.__name__}"
    try:
        c.store.count()
        checks["vector_store"] = "ok"
    except Exception as exc:
        checks["vector_store"] = f"error: {exc.__class__.__name__}"
    if c.settings.queue_mode == "rq":
        from ..jobs.queue import get_queue
        try:
            get_queue(c.settings).connection.ping()
            checks["redis"] = "ok"
        except Exception:
            checks["redis"] = "unavailable"
    ok = all(v == "ok" for v in checks.values())
    if not ok:
        raise HTTPException(503, checks)
    return {"status": "ready", "checks": checks, "embedder": c.embedder.name,
            "semantic_embedder": c.embedder.semantic, "llm": c.llm.name, "reranker": getattr(c.retriever.reranker, "name", None)}


# -------------------------------------------------------------------- auth
@api.post("/auth/login", response_model=sc.TokenOut, tags=["auth"])
def login(body: sc.LoginIn, c: C, db: DB) -> sc.TokenOut:
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if u is None or not u.is_active or not verify_password(body.password, u.password_hash):
        audit(db, None, "login_failed", email=body.email.lower())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")
    audit(db, u, "login")
    return sc.TokenOut(access_token=create_token(u.id, u.role.value, c.settings.jwt_secret,
                                                 c.settings.jwt_ttl_minutes))


@api.get("/auth/me", response_model=sc.UserOut, tags=["auth"])
def me(user: CurrentUser) -> User:
    return user


# ------------------------------------------------------------- collections
def _col_out(db: Session, col: Collection) -> sc.CollectionOut:
    n = db.scalar(select(func.count()).select_from(Document).where(Document.collection_id == col.id)) or 0
    return sc.CollectionOut(id=col.id, name=col.name, description=col.description,
                            created_at=col.created_at, document_count=n)


@api.get("/collections", response_model=list[sc.CollectionOut], tags=["collections"])
def list_collections(user: CurrentUser, db: DB) -> list[sc.CollectionOut]:
    ids = accessible_collection_ids(db, user)
    rows = db.scalars(select(Collection).where(Collection.id.in_(ids)).order_by(Collection.name)).all()
    return [_col_out(db, r) for r in rows]


@api.post("/collections", response_model=sc.CollectionOut, status_code=201, tags=["collections"])
def create_collection(body: sc.CollectionIn, user: Writer, db: DB) -> sc.CollectionOut:
    if db.scalar(select(Collection).where(Collection.name == body.name)):
        raise HTTPException(409, "collection name already exists")
    col = Collection(name=body.name, description=body.description, owner_id=user.id)
    db.add(col)
    db.commit()
    audit(db, user, "collection_create", collection_id=col.id)
    return _col_out(db, col)


@api.get("/collections/{cid}", response_model=sc.CollectionOut, tags=["collections"])
def get_collection(cid: str, user: CurrentUser, db: DB) -> sc.CollectionOut:
    return _col_out(db, require_collection(db, user, cid))


@api.put("/collections/{cid}/members", tags=["collections"])
def set_members(cid: str, body: sc.MembersIn, user: Admin, db: DB) -> dict[str, int]:
    col = db.get(Collection, cid)
    if col is None:
        raise HTTPException(404, "collection not found")
    valid = set(db.scalars(select(User.id).where(User.id.in_(body.user_ids))).all())
    col.members = [CollectionMember(collection_id=cid, user_id=u) for u in sorted(valid)]
    db.commit()
    audit(db, user, "collection_members_set", collection_id=cid, count=len(valid))
    return {"members": len(valid)}


@api.delete("/collections/{cid}", status_code=204, tags=["collections"])
def delete_collection(cid: str, user: Admin, c: C, db: DB) -> None:
    col = db.get(Collection, cid)
    if col is None:
        raise HTTPException(404, "collection not found")
    if any(d.status in {DocStatus.PROCESSING, DocStatus.QUEUED} for d in col.documents):
        raise HTTPException(409, "Indexing in progress")
    for d in list(col.documents):
        c.store.delete_document(d.id)
        Path(d.storage_path).unlink(missing_ok=True)
    db.delete(col)
    db.commit()
    audit(db, user, "collection_delete", collection_id=cid)


# --------------------------------------------------------------- documents
def _run_ingest(c: Any, document_id: str) -> None:
    s = c.settings
    ingest_document(document_id, c.sf, c.store, s.parser, s.chunk_target_chars, s.chunk_overlap_chars)


def _dispatch(c: Any, bg: BackgroundTasks, db: Session, doc: Document) -> None:
    doc.status, doc.error = DocStatus.QUEUED, None
    db.commit()
    if c.settings.queue_mode == "rq":
        from ..jobs.queue import enqueue_ingest

        try:
            enqueue_ingest(c.settings, doc.id)
        except Exception as exc:
            doc.status, doc.error = DocStatus.FAILED, "Queue unavailable. Retry indexing."
            db.commit()
            raise HTTPException(503, doc.error) from exc
    else:
        bg.add_task(_run_ingest, c, doc.id)


@api.post("/collections/{cid}/documents", response_model=sc.DocumentOut, status_code=202, tags=["documents"])
def upload_document(
    cid: str, file: Annotated[UploadFile, File()], user: Writer, c: C, db: DB, bg: BackgroundTasks,
) -> Document:
    require_collection(db, user, cid)
    content = file.file.read(c.settings.max_upload_mb * 1024 * 1024 + 1)
    name = safe_filename(file.filename or "document.pdf")
    try:
        validate_upload(name, content, c.settings.max_upload_mb)
    except UploadRejected as exc:
        raise HTTPException(400, str(exc)) from exc
    digest = sha256_bytes(content)
    dup = db.scalar(select(Document).where(Document.collection_id == cid, Document.sha256 == digest))
    if dup:
        raise HTTPException(409, f"duplicate of existing document {dup.id} ({dup.filename})")
    updir = c.settings.upload_dir / cid
    updir.mkdir(parents=True, exist_ok=True)
    doc = Document(collection_id=cid, filename=name, sha256=digest, size_bytes=len(content),
                   storage_path="", uploaded_by=user.id)
    db.add(doc)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Duplicate document or collection no longer available") from exc
    path = updir / f"{doc.id}.pdf"
    try:
        path.write_bytes(content)
        doc.storage_path = str(path)
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    audit(db, user, "document_upload", document_id=doc.id, sha256=digest)
    _dispatch(c, bg, db, doc)
    return doc


@api.get("/documents", response_model=list[sc.DocumentOut], tags=["documents"])
def list_documents(user: CurrentUser, db: DB, collection_id: str | None = None,
                   status_: str | None = None) -> list[Document]:
    ids = accessible_collection_ids(db, user)
    q = select(Document).where(Document.collection_id.in_(ids))
    if collection_id:
        q = q.where(Document.collection_id == collection_id)
    if status_:
        q = q.where(Document.status == status_)
    return list(db.scalars(q.order_by(Document.created_at.desc())).all())


def _doc_for(db: Session, user: User, doc_id: str) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None or doc.collection_id not in accessible_collection_ids(db, user):
        raise HTTPException(404, "document not found")
    return doc


@api.get("/documents/{doc_id}", response_model=sc.DocumentOut, tags=["documents"])
def get_document(doc_id: str, user: CurrentUser, db: DB) -> Document:
    return _doc_for(db, user, doc_id)


def _editable_document(db: Session, user: User, doc_id: str) -> Document:
    doc = _doc_for(db, user, doc_id)
    db.refresh(doc, with_for_update=True)
    if user.role != Role.ADMIN and user.id not in {doc.uploaded_by, require_collection(db,user,doc.collection_id).owner_id}:
        raise HTTPException(403, "Only the uploader or collection owner may change this document")
    if doc.status in {DocStatus.PROCESSING, DocStatus.QUEUED}:
        raise HTTPException(409, "Indexing in progress")
    return doc


@api.post("/documents/{doc_id}/reindex", response_model=sc.DocumentOut, status_code=202, tags=["documents"])
def reindex(doc_id: str, user: Writer, c: C, db: DB, bg: BackgroundTasks) -> Document:
    doc = _editable_document(db, user, doc_id)
    doc.version += 1
    _dispatch(c, bg, db, doc)
    audit(db, user, "document_reindex", document_id=doc.id, version=doc.version)
    return doc


@api.delete("/documents/{doc_id}", status_code=204, tags=["documents"])
def delete_document(doc_id: str, user: Writer, c: C, db: DB) -> None:
    doc = _editable_document(db, user, doc_id)
    c.store.delete_document(doc.id)
    Path(doc.storage_path).unlink(missing_ok=True)
    db.delete(doc)
    db.commit()
    audit(db, user, "document_delete", document_id=doc_id)


# -------------------------------------------------------------- retrieval
def _scope(db: Session, user: User, requested: list[str] | None) -> list[str]:
    allowed = accessible_collection_ids(db, user)
    if requested is None:
        return allowed
    bad = set(requested) - set(allowed)
    if bad:
        raise HTTPException(404, "collection not found")
    return requested


def _check_mode(mode: str) -> None:
    if mode not in VALID_MODES:
        raise HTTPException(422, f"mode must be one of {sorted(VALID_MODES)}")


@api.post("/retrieval/search", response_model=list[sc.HitOut], tags=["retrieval"])
def search(body: sc.SearchIn, user: CurrentUser, c: C, db: DB) -> list[sc.HitOut]:
    _check_mode(body.mode)
    if body.rerank and c.retriever.reranker is None:
        raise HTTPException(422, "No reranker configured")
    cols = _scope(db, user, body.collection_ids)
    hits = c.retriever.retrieve(body.query, collection_ids=cols, top_k=body.top_k, mode=body.mode,
                                rerank=body.rerank)
    return [sc.HitOut(chunk_id=h.chunk_id, score=h.score, document_id=h.document_id,
                      document_name=h.document_name, page=h.page, section=h.section, text=h.text)
            for h in hits]


# -------------------------------------------------------------------- chat
@api.post("/chat", response_model=sc.ChatOut, tags=["chat"])
def chat(body: sc.ChatIn, user: CurrentUser, c: C, db: DB) -> sc.ChatOut:
    _check_mode(body.mode)
    if body.rerank and c.retriever.reranker is None:
        raise HTTPException(422, "No reranker configured")
    cols = _scope(db, user, body.collection_ids)
    conv = db.get(Conversation, body.conversation_id) if body.conversation_id else None
    if body.conversation_id and (conv is None or conv.user_id != user.id):
        raise HTTPException(404, "conversation not found")
    if conv is None:
        conv = Conversation(user_id=user.id, title=body.question[:80])
        db.add(conv)
        db.flush()
    db.add(Message(conversation_id=conv.id, role="user", content=body.question))
    ans = c.rag.answer(body.question, collection_ids=cols, top_k=body.top_k, mode=body.mode,
                       rerank=body.rerank)
    cites = [sc.CitationOut(**cit.__dict__) for cit in ans.citations]
    msg = Message(conversation_id=conv.id, role="assistant", content=ans.text,
                  citations=[x.model_dump() for x in cites], abstained=ans.abstained,
                  meta={"reason": ans.reason, "latency_ms": ans.latency_ms, "llm": ans.llm,
                        "mode": body.mode, "top_k": body.top_k})
    db.add(msg)
    db.commit()
    audit(db, user, "chat", conversation_id=conv.id, abstained=ans.abstained)
    return sc.ChatOut(conversation_id=conv.id, message_id=msg.id, answer=ans.text,
                      abstained=ans.abstained, reason=ans.reason, citations=cites,
                      latency_ms=ans.latency_ms, llm=ans.llm, warnings=ans.warnings)


@api.get("/conversations", tags=["chat"])
def list_conversations(user: CurrentUser, db: DB) -> list[dict[str, Any]]:
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id)
                      .order_by(Conversation.created_at.desc()).limit(100)).all()
    return [{"id": r.id, "title": r.title, "created_at": r.created_at} for r in rows]


@api.get("/conversations/{conv_id}", tags=["chat"])
def get_conversation(conv_id: str, user: CurrentUser, db: DB) -> dict[str, Any]:
    conv = db.get(Conversation, conv_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(404, "conversation not found")
    cited = {c["document_id"] for m in conv.messages for c in m.citations}
    if cited:
        visible = set(db.scalars(select(Document.id).where(Document.id.in_(cited), Document.collection_id.in_(accessible_collection_ids(db, user)))))
        if cited != visible:
            raise HTTPException(404, "conversation not found")
    return {"id": conv.id, "title": conv.title, "messages": [
        {"id": m.id, "role": m.role, "content": m.content, "citations": m.citations,
         "abstained": m.abstained, "meta": m.meta, "created_at": m.created_at} for m in conv.messages]}


# -------------------------------------------------------------- evaluation
@api.post("/evaluations", response_model=sc.EvalOut, status_code=201, tags=["evaluation"])
def run_eval(body: sc.EvalIn, user: Writer, c: C, db: DB) -> EvaluationRun:
    require_collection(db, user, body.collection_id)
    jsonl = Path("data/benchmarks/financebench/financebench_open_source.jsonl")
    if not jsonl.exists():
        raise HTTPException(409, "benchmark data missing: run scripts/download_financebench.py")
    docs = db.scalars(select(Document).where(Document.collection_id == body.collection_id,
                                             Document.status == DocStatus.INDEXED)).all()
    names = {d.filename.removesuffix(".pdf") for d in docs}
    rr = c.retriever.reranker
    t0 = time.time()
    metrics = run_retrieval_eval(c.retriever, jsonl, body.collection_id, names, list(body.modes),
                                 body.max_questions, c.embedder.name,
                                 getattr(rr, "name", "none") if rr else "none")
    run = EvaluationRun(created_by=user.id, config=body.model_dump(), metrics=metrics,
                        notes=f"duration_s={time.time() - t0:.1f}; semantic_embedder={c.embedder.semantic}")
    db.add(run)
    db.commit()
    audit(db, user, "evaluation_run", run_id=run.id)
    return run


@api.get("/evaluations", response_model=list[sc.EvalOut], tags=["evaluation"])
def list_evals(user: CurrentUser, db: DB) -> list[EvaluationRun]:
    return list(db.scalars(select(EvaluationRun).where(EvaluationRun.config["collection_id"].as_string().in_(accessible_collection_ids(db, user))).order_by(EvaluationRun.created_at.desc()).limit(50)).all())


@api.get("/evaluations/{eid}", response_model=sc.EvalOut, tags=["evaluation"])
def get_eval(eid: str, user: CurrentUser, db: DB) -> EvaluationRun:
    run = db.get(EvaluationRun, eid)
    if run is None or run.config.get("collection_id") not in accessible_collection_ids(db, user):
        raise HTTPException(404, "evaluation not found")
    return run


# ------------------------------------------------------------------- admin
@api.get("/admin/users", response_model=list[sc.UserOut], tags=["admin"])
def admin_users(user: Admin, db: DB) -> list[User]:
    return list(db.scalars(select(User).order_by(User.email)).all())


@api.post("/admin/users", response_model=sc.UserOut, status_code=201, tags=["admin"])
def admin_create_user(body: sc.UserCreate, user: Admin, db: DB) -> User:
    if body.role not in {r.value for r in Role}:
        raise HTTPException(422, "invalid role")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "email already exists")
    u = User(email=email, name=body.name, password_hash=hash_password(body.password), role=Role(body.role))
    db.add(u)
    db.commit()
    audit(db, user, "user_create", target=u.id, role=u.role.value)
    return u


@api.patch("/admin/users/{uid}", response_model=sc.UserOut, tags=["admin"])
def admin_patch_user(uid: str, body: sc.UserPatch, user: Admin, db: DB) -> User:
    u = db.get(User, uid)
    if u is None:
        raise HTTPException(404, "user not found")
    if body.role is not None:
        if body.role not in {r.value for r in Role}:
            raise HTTPException(422, "invalid role")
        u.role = Role(body.role)
    if body.is_active is not None:
        if u.id == user.id and not body.is_active:
            raise HTTPException(400, "cannot disable yourself")
        u.is_active = body.is_active
    if body.name is not None:
        u.name = body.name
    db.commit()
    audit(db, user, "user_update", target=u.id)
    return u


@api.get("/admin/audit", tags=["admin"])
def admin_audit(user: Admin, db: DB, limit: int = 100) -> list[dict[str, Any]]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500))).all()
    return [{"id": r.id, "user_id": r.user_id, "action": r.action, "detail": r.detail,
             "created_at": r.created_at} for r in rows]


@api.get("/admin/stats", tags=["admin"])
def admin_stats(user: Admin, c: C, db: DB) -> dict[str, Any]:
    by_status = dict(db.execute(select(Document.status, func.count()).group_by(Document.status)).all())
    return {
        "users": db.scalar(select(func.count()).select_from(User)),
        "collections": db.scalar(select(func.count()).select_from(Collection)),
        "documents": {str(k.value if hasattr(k, "value") else k): v for k, v in by_status.items()},
        "chunks_indexed": c.store.count(),
        "embedder": {"name": c.embedder.name, "semantic": c.embedder.semantic},
        "llm": {"name": c.llm.name, "external": c.llm.external},
        "queue_mode": c.settings.queue_mode,
    }
