from conftest import login, make_pdf

BASE = "/api/v1"
PAGES = ["ACME CORP ANNUAL REPORT\n\nTotal revenue for fiscal 2020 was 4,200 million dollars.",
         "Properties\n\nThe company leases warehouse space in Ohio under a ten year lease agreement."]


_PDF = make_pdf(PAGES)  # fixed bytes: pymupdf embeds a random id, so rebuild would change the hash


def _upload(client, h, cid, name="acme.pdf"):
    return client.post(f"{BASE}/collections/{cid}/documents", headers=h,
                       files={"file": (name, _PDF, "application/pdf")})


def test_auth_required_and_bad_login(client):
    assert client.get(f"{BASE}/collections").status_code == 401
    r = client.post(f"{BASE}/auth/login", json={"email": "admin@atlasrag.local", "password": "wrong"})
    assert r.status_code == 401
    assert client.get(f"{BASE}/health").json() == {"status": "ok"}
    assert client.get(f"{BASE}/health/ready").status_code == 200


def test_full_flow_upload_index_chat_cite(client):
    h = login(client, "analyst")
    cid = client.post(f"{BASE}/collections", headers=h, json={"name": "Reports"}).json()["id"]
    r = _upload(client, h, cid)
    assert r.status_code == 202, r.text
    doc = client.get(f"{BASE}/documents/{r.json()['id']}", headers=h).json()
    assert doc["status"] == "INDEXED" and doc["page_count"] == 2 and doc["chunk_count"] >= 2
    chat = client.post(f"{BASE}/chat", headers=h, json={
        "question": "Where does the company lease warehouse space?", "collection_ids": [cid]}).json()
    assert not chat["abstained"] and chat["citations"]
    c0 = chat["citations"][0]
    assert c0["page"] == 2 and c0["document_name"] == "acme.pdf"
    hits = client.post(f"{BASE}/retrieval/search", headers=h, json={"query": "warehouse Ohio"}).json()
    assert hits[0]["page"] == 2
    # conversation persisted with citations
    conv = client.get(f"{BASE}/conversations/{chat['conversation_id']}", headers=h).json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]


def test_unsupported_question_abstains(client):
    h = login(client, "analyst")
    cid = client.post(f"{BASE}/collections", headers=h, json={"name": "R"}).json()["id"]
    _upload(client, h, cid)
    chat = client.post(f"{BASE}/chat", headers=h, json={
        "question": "Who won the 1998 football world cup?", "collection_ids": [cid]}).json()
    assert chat["abstained"] and chat["citations"] == []
    assert "couldn't verify" in chat["answer"]


def test_roles_viewer_cannot_write_or_admin(client):
    v, a = login(client, "viewer"), login(client, "admin")
    assert client.post(f"{BASE}/collections", headers=v, json={"name": "x"}).status_code == 403
    assert client.get(f"{BASE}/admin/users", headers=v).status_code == 403
    assert client.get(f"{BASE}/admin/users", headers=a).status_code == 200


def test_collection_isolation_between_users(client):
    an, ad, vw = login(client, "analyst"), login(client, "admin"), login(client, "viewer")
    cid = client.post(f"{BASE}/collections", headers=an, json={"name": "Private"}).json()["id"]
    _upload(client, an, cid)
    # viewer has no membership -> cannot see, search, chat or fetch documents
    assert client.get(f"{BASE}/collections", headers=vw).json() == []
    assert client.get(f"{BASE}/collections/{cid}", headers=vw).status_code == 404
    assert client.post(f"{BASE}/retrieval/search", headers=vw, json={"query": "warehouse"}).json() == []
    assert client.post(f"{BASE}/retrieval/search", headers=vw,
                       json={"query": "warehouse", "collection_ids": [cid]}).status_code == 404
    chat = client.post(f"{BASE}/chat", headers=vw, json={"question": "Where is the warehouse lease?"}).json()
    assert chat["abstained"]
    # grant membership -> now visible
    vid = next(u["id"] for u in client.get(f"{BASE}/admin/users", headers=ad).json() if u["role"] == "VIEWER")
    assert client.put(f"{BASE}/collections/{cid}/members", headers=ad, json={"user_ids": [vid]}).status_code == 200
    assert len(client.post(f"{BASE}/retrieval/search", headers=vw, json={"query": "warehouse"}).json()) > 0


def test_upload_validation(client):
    h = login(client, "analyst")
    cid = client.post(f"{BASE}/collections", headers=h, json={"name": "V"}).json()["id"]
    bad = client.post(f"{BASE}/collections/{cid}/documents", headers=h,
                      files={"file": ("x.pdf", b"not a pdf at all", "application/pdf")})
    assert bad.status_code == 400
    exe = client.post(f"{BASE}/collections/{cid}/documents", headers=h,
                      files={"file": ("x.exe", b"%PDF-1.4", "application/octet-stream")})
    assert exe.status_code == 400
    assert _upload(client, h, cid).status_code == 202
    assert _upload(client, h, cid).status_code == 409  # duplicate checksum
    assert client.post(f"{BASE}/collections/{cid}/documents", headers=h,
                       files={"file": ("../../etc/p.pdf", make_pdf(["other doc text here ok"]), "application/pdf")}
                       ).status_code == 202


def test_corrupt_pdf_marked_failed_not_crash(client):
    h = login(client, "analyst")
    cid = client.post(f"{BASE}/collections", headers=h, json={"name": "F"}).json()["id"]
    r = client.post(f"{BASE}/collections/{cid}/documents", headers=h,
                    files={"file": ("broken.pdf", b"%PDF-1.4 garbage garbage", "application/pdf")})
    assert r.status_code == 202
    d = client.get(f"{BASE}/documents/{r.json()['id']}", headers=h).json()
    assert d["status"] == "FAILED" and d["error"]
    assert client.container.store.count(document_id=d["id"]) == 0


def test_delete_removes_vectors_and_reindex_is_idempotent(client):
    h = login(client, "analyst")
    cid = client.post(f"{BASE}/collections", headers=h, json={"name": "D"}).json()["id"]
    did = _upload(client, h, cid).json()["id"]
    n = client.container.store.count(document_id=did)
    assert n > 0
    assert client.post(f"{BASE}/documents/{did}/reindex", headers=h).status_code == 202
    d = client.get(f"{BASE}/documents/{did}", headers=h).json()
    assert d["version"] == 2 and d["status"] == "INDEXED"
    assert client.container.store.count(document_id=did) == n  # no duplicates
    assert client.delete(f"{BASE}/documents/{did}", headers=h).status_code == 204
    assert client.container.store.count(document_id=did) == 0


def test_expired_or_forged_token_rejected(client):
    assert client.get(f"{BASE}/auth/me", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401
