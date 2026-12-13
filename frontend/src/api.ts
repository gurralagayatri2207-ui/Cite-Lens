export type Role = "ADMIN" | "ANALYST" | "VIEWER";
export interface User { id: string; email: string; name: string; role: Role; is_active: boolean }
export interface Collection { id: string; name: string; description: string; document_count: number; created_at: string }
export interface Doc {
  id: string; collection_id: string; filename: string; sha256: string; size_bytes: number;
  status: "UPLOADED" | "QUEUED" | "PROCESSING" | "INDEXED" | "FAILED"; error: string | null;
  page_count: number; chunk_count: number; version: number; parser: string | null; embedder: string | null;
  created_at: string; updated_at: string;
}
export interface Citation { marker: number; chunk_id: string; document_id: string; document_name: string; page: number; quote: string; section: string | null }
export interface ChatReply { conversation_id: string; message_id: string; answer: string; abstained: boolean; reason: string | null; citations: Citation[]; latency_ms: number; llm: string; warnings: string[] }
export interface EvalRun { id: string; status: string; config: Record<string, unknown>; metrics: EvalMetrics; notes: string; created_at: string }
export interface EvalMetrics {
  embedder?: string; reranker?: string; questions_evaluated?: number; questions_total?: number;
  questions_skipped_missing_documents?: number; metric_definition?: string;
  modes?: Record<string, { "precision@5"?: number; "p50_latency_ms"?: number; "recall@3"?: number; "recall@5"?: number; "recall@10"?: number; mrr?: number; "ndcg@10"?: number; status?: string }>;
}

const KEY = "atlasrag.token";
let memToken: string | null = null;
export const tokenStore = {
  get(): string | null {
    if (memToken) return memToken;
    try { return localStorage.getItem(KEY); } catch { return null; }
  },
  set(t: string | null) {
    memToken = t;
    try { if (t) localStorage.setItem(KEY, t); else localStorage.removeItem(KEY); } catch { /* storage unavailable */ }
  },
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const t = tokenStore.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const res = await fetch(`/api/v1${path}`, { ...init, headers });
  if (res.status === 401) tokenStore.set(null);
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j); } catch { /* not json */ }
    throw new ApiError(res.status, msg);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const post = <T,>(p: string, body?: unknown) => api<T>(p, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
