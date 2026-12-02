import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, post, type Collection } from "../api";
import { useAuth } from "../auth";

export default function Collections() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: () => post("/collections", { name, description: desc }),
    onSuccess: () => { setName(""); setDesc(""); setErr(null); qc.invalidateQueries({ queryKey: ["collections"] }); },
    onError: (e: Error) => setErr(e.message),
  });
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Collections</h1>
      {user?.role !== "VIEWER" && (
        <form className="card flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
          <label className="text-sm">Name<input className="input mt-1" value={name} onChange={(e) => setName(e.target.value)} required /></label>
          <label className="min-w-[16rem] flex-1 text-sm">Description<input className="input mt-1" value={desc} onChange={(e) => setDesc(e.target.value)} /></label>
          <button className="btn" disabled={create.isPending}>Create collection</button>
        </form>
      )}
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {cols.data?.map((c) => (
          <div key={c.id} className="card"><div className="font-medium">{c.name}</div>
            <p className="text-sm text-slate-500">{c.description || "No description"}</p>
            <p className="mt-2 text-xs text-slate-500">{c.document_count} documents</p></div>
        ))}
        {cols.data?.length === 0 && <p className="text-sm text-slate-500">No collections visible to you.</p>}
      </div>
    </div>
  );
}
