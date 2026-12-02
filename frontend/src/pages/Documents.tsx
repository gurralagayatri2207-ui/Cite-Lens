import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { api, post, type Collection, type Doc } from "../api";
import { useAuth } from "../auth";

const COLOR: Record<string, string> = {
  INDEXED: "bg-green-100 text-green-800", FAILED: "bg-red-100 text-red-800",
  PROCESSING: "bg-blue-100 text-blue-800", QUEUED: "bg-amber-100 text-amber-800", UPLOADED: "bg-slate-200 text-slate-800",
};

export default function Documents() {
  const { user } = useAuth();
  const canWrite = user?.role !== "VIEWER";
  const qc = useQueryClient();
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const [cid, setCid] = useState("");
  const docs = useQuery({
    queryKey: ["documents", cid], queryFn: () => api<Doc[]>(`/documents${cid ? `?collection_id=${cid}` : ""}`),
    refetchInterval: (q) => (q.state.data?.some((d) => d.status === "QUEUED" || d.status === "PROCESSING") ? 2000 : false),
  });
  const file = useRef<HTMLInputElement>(null);
  const [err, setErr] = useState<string | null>(null);
  const upload = useMutation({
    mutationFn: async (f: File) => { const fd = new FormData(); fd.append("file", f); return api(`/collections/${cid}/documents`, { method: "POST", body: fd }); },
    onSuccess: () => { setErr(null); qc.invalidateQueries({ queryKey: ["documents"] }); },
    onError: (e: Error) => setErr(e.message),
  });
  const del = useMutation({ mutationFn: (id: string) => api(`/documents/${id}`, { method: "DELETE" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }), onError: (e: Error) => setErr(e.message) });
  const reindex = useMutation({ mutationFn: (id: string) => post(`/documents/${id}/reindex`), onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }), onError: (e: Error) => setErr(e.message) });
  const name = (id: string) => cols.data?.find((c) => c.id === id)?.name ?? id.slice(0, 6);
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-xl font-semibold">Document Library</h1>
        <select aria-label="Collection filter" className="input w-auto" value={cid} onChange={(e) => setCid(e.target.value)}>
          <option value="">All collections</option>
          {cols.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        {canWrite && (<>
          <input ref={file} type="file" accept="application/pdf,.pdf" className="hidden" aria-label="Upload PDF"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = ""; }} />
          <button className="btn" disabled={!cid || upload.isPending} title={cid ? "" : "Pick a collection first"} onClick={() => file.current?.click()}><Upload size={16} />{upload.isPending ? "Uploading…" : "Upload PDF"}</button>
        </>)}
      </header>
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      <div className="card overflow-x-auto p-0">
        <table className="w-full">
          <thead><tr><th className="th">Name</th><th className="th">Collection</th><th className="th">Status</th><th className="th">Pages</th><th className="th">Chunks</th><th className="th">v</th><th className="th" /></tr></thead>
          <tbody>
            {docs.data?.map((d) => (
              <tr key={d.id} className="border-t border-slate-100 dark:border-slate-700">
                <td className="td font-medium">{d.filename}{d.error && <div className="text-xs font-normal text-red-600">{d.error}</div>}</td>
                <td className="td">{name(d.collection_id)}</td>
                <td className="td"><span className={`rounded px-2 py-0.5 text-xs ${COLOR[d.status]}`}>{d.status}</span></td>
                <td className="td">{d.page_count}</td><td className="td">{d.chunk_count}</td><td className="td">{d.version}</td>
                <td className="td text-right">{canWrite && (<>
                  <button className="btn-ghost mr-1 px-2 py-1" aria-label={`Reindex ${d.filename}`} onClick={() => reindex.mutate(d.id)}><RefreshCw size={14} /></button>
                  <button className="btn-ghost px-2 py-1" aria-label={`Delete ${d.filename}`} onClick={() => { if (confirm(`Delete ${d.filename}? This removes its vectors.`)) del.mutate(d.id); }}><Trash2 size={14} /></button>
                </>)}</td>
              </tr>
            ))}
            {docs.data?.length === 0 && <tr><td className="td text-slate-500" colSpan={7}>No documents yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
