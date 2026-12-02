import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { useAuth } from "../auth";

export default function SettingsPage() {
  const { user } = useAuth();
  const ready = useQuery({ queryKey: ["ready"], queryFn: () => api<{ embedder: string; semantic_embedder: boolean; llm: string; checks: Record<string, string> }>("/health/ready") });
  return (
    <div className="max-w-xl space-y-4">
      <h1 className="text-xl font-semibold">Settings</h1>
      <section className="card text-sm"><h2 className="mb-1 font-medium">Account</h2><div>{user?.email}</div><div className="text-slate-500">Role: {user?.role}</div></section>
      <section className="card text-sm"><h2 className="mb-1 font-medium">Runtime (read-only)</h2>
        {ready.data ? (<ul className="space-y-1"><li>Embedder: {ready.data.embedder} {ready.data.semantic_embedder ? "" : <span className="text-amber-600">(lexical fixture, not semantic)</span>}</li><li>Answer model: {ready.data.llm}</li>
          {Object.entries(ready.data.checks).map(([k, v]) => <li key={k}>{k}: {v}</li>)}</ul>) : <span className="text-slate-500">Loading…</span>}
        <p className="mt-2 text-xs text-slate-500">Models and providers are configured on the server through environment variables; see the README.</p></section>
    </div>
  );
}
