import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type Collection, type Doc, type EvalRun } from "../api";

export default function Overview() {
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const docs = useQuery({ queryKey: ["documents", ""], queryFn: () => api<Doc[]>("/documents") });
  const evals = useQuery({ queryKey: ["evals"], queryFn: () => api<EvalRun[]>("/evaluations") });
  const by = (s: string) => docs.data?.filter((d) => d.status === s).length ?? 0;
  const tiles = [["Collections", cols.data?.length ?? 0], ["Documents", docs.data?.length ?? 0], ["Indexed", by("INDEXED")], ["Failed", by("FAILED")]];
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Overview</h1>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{tiles.map(([k, v]) => <div key={k} className="card"><div className="text-xs uppercase text-slate-500">{k}</div><div className="text-2xl font-semibold">{v}</div></div>)}</div>
      <div className="card text-sm">
        {evals.data?.[0] ? <>Latest evaluation: {evals.data[0].metrics.questions_evaluated} questions, embedder {evals.data[0].metrics.embedder}. <Link className="text-brand-600 underline" to="/evaluation">View</Link></> : <>No evaluation has been run yet. <Link className="text-brand-600 underline" to="/evaluation">Go to Evaluation</Link></>}
      </div>
    </div>
  );
}
