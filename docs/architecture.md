# CiteLens request flow

```mermaid
flowchart TD
  UI[React and TypeScript] --> API[FastAPI rate limits and JWT]
  API --> SQL[(PostgreSQL users, ACLs, metadata and audit)]
  API --> Upload[PDF validation and collection SHA-256]
  Upload --> Files[Shared PDF storage]
  Upload --> Queue[Redis and RQ]
  Files --> Worker[PyMuPDF page extraction and chunking]
  Queue --> Worker
  Worker --> SQL
  Worker --> Index[BGE and sparse term weights]
  Index --> Q[(Qdrant)]
  API --> Scope[Question validation and authorized collections]
  Scope --> Search[Filtered keyword, dense or hybrid retrieval]
  Q --> Search
  Search --> Check[SQL status, model and version check]
  SQL --> Check
  Check --> Rank[Optional MiniLM cross-encoder]
  Rank --> Gate[Sentence evidence and conflict checks]
  Gate --> Select[Extractive, Ollama or OpenAI source selection]
  Gate --> Verify[Validate IDs and render source quotes]
  Select --> Verify
  Verify --> Reply[Answer with page citations or abstain]
  Reply --> SQL
  Reply --> UI
```

The workflow has bounded stages and no autonomous tool execution. Ordinary Python branches cover the selection, conflict and refusal paths. LangGraph adds no required persistence or routing here. SQL determines access and active document versions. Qdrant stores passage text, page, section and vector data. Local mode substitutes SQLite, embedded Qdrant and FastAPI background tasks.
