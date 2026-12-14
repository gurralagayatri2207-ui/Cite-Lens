import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useState } from "react";
import { api, post, type Collection, type EvalRun } from "../api";
import { useAuth } from "../auth";

export function EvalTable({ run }: { run: EvalRun }) {
  const m = run.metrics;
  const modes = Object.entries(m.modes ?? {});
  const data = ["recall@3", "recall@5", "recall@10", "mrr", "ndcg@10"].map((k) => ({
    metric: k, ...Object.fromEntries(modes.filter(([, v]) => !v.status).map(([n, v]) => [n, (v as Record<string, number>)[k]])) }));
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600 dark:text-slate-400">
        Embedder <b>{m.embedder}</b> · reranker <b>{m.reranker}</b> · {m.questions_evaluated}/{m.questions_total} questions evaluated
        {m.questions_skipped_missing_documents ? ` (${m.questions_skipped_missing_documents} skipped: documents not indexed)` : ""}
      </p>
      <p className="text-xs text-slate-500">{m.metric_definition}. {run.notes}</p>
      <div className="card overflow-x-auto p-0">
        <table className="w-full"><thead><tr><th className="th">Mode</th><th className="th">R@3</th><th className="th">R@5</th><th className="th">R@10</th><th className="th">P@5</th><th className="th">p50 ms</th><th className="th">MRR</th><th className="th">nDCG@10</th></tr></thead>
          <tbody>{modes.map(([n, v]) => (
            <tr key={n} className="border-t border-slate-100 dark:border-slate-700"><td className="td font-medium">{n}</td>
              {v.status ? <td className="td text-slate-500" colSpan={7}>{v.status}</td> : (<>
                <td className="td">{v["recall@3"]}</td><td className="td">{v["recall@5"]}</td><td className="td">{v["recall@10"]}</td><td className="td">{v["precision@5"]}</td><td className="td">{v.p50_latency_ms}</td><td className="td">{v.mrr}</td><td className="td">{v["ndcg@10"]}</td></>)}
            </tr>))}</tbody></table>
      </div>
      <div className="card h-72" aria-label="Metrics chart">
        <ResponsiveContainer><BarChart data={data}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="metric" /><YAxis domain={[0, 1]} /><Tooltip /><Legend />
          {modes.filter(([, v]) => !v.status).map(([n], i) => <Bar key={n} dataKey={n} fill={["#147663", "#cf7734", "#4564a3", "#834d88"][i % 4]} />)}</BarChart></ResponsiveContainer>
      </div>
    </div>
  );
}

export default function Evaluation() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const runs = useQuery({ queryKey: ["evals"], queryFn: () => api<EvalRun[]>("/evaluations") });
  const [cid, setCid] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const run = useMutation({ mutationFn: () => post<EvalRun>("/evaluations", { collection_id: cid }), onSuccess: () => { setErr(null); qc.invalidateQueries({ queryKey: ["evals"] }); }, onError: (e: Error) => setErr(e.message) });
  const latest = runs.data?.[0];
  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-xl font-semibold">Evaluation</h1>
        {user?.role !== "VIEWER" && (<>
          <select aria-label="Collection to evaluate" className="input w-auto" value={cid} onChange={(e) => setCid(e.target.value)}>
            <option value="">Select collection…</option>{cols.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
          <button className="btn" disabled={!cid || run.isPending} onClick={() => run.mutate()}>{run.isPending ? "Running…" : "Run FinanceBench retrieval eval"}</button></>)}
      </header>
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      {latest ? <EvalTable run={latest} /> : <p className="text-sm text-slate-500">No evaluation runs yet. Download FinanceBench with <code>scripts/download_financebench.py</code>, index it into a collection, then run an evaluation. No numbers are shown until a real run exists.</p>}
    </div>
  );
}
