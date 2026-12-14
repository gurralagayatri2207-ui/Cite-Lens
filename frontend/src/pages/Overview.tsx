import { ArrowUpRight, CircleAlert, FileCheck2, Files, FolderOpen, MessageSquareText } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api, type Collection, type Doc, type EvalRun } from "../api";

export default function Overview() {
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const docs = useQuery({ queryKey: ["documents", ""], queryFn: () => api<Doc[]>("/documents") });
  const evals = useQuery({ queryKey: ["evals"], queryFn: () => api<EvalRun[]>("/evaluations") });
  const by = (s: string) => docs.data?.filter((d) => d.status === s).length ?? 0;
  const latest = evals.data?.[0]?.metrics;
  const recent = [...(docs.data ?? [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0, 5);
  const tiles = [
    { label: "Collections", value: cols.data?.length, Icon: FolderOpen },
    { label: "Documents", value: docs.data?.length, Icon: Files },
    { label: "Indexed", value: by("INDEXED"), Icon: FileCheck2 },
    { label: "Failed", value: by("FAILED"), Icon: CircleAlert },
  ];
  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1>Overview</h1>
        <Link className="btn" to="/chat"><MessageSquareText size={17} />Ask a question</Link>
      </header>
      {(cols.isError || docs.isError || evals.isError) && <p role="alert">Some workspace data could not be loaded.</p>}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {tiles.map(({ label, value, Icon }) => (
          <div key={label} className="card">
            <div className="flex flex-wrap items-center justify-between gap-1 text-sm text-slate-600 dark:text-slate-300">
              {label}<Icon size={18} className={label === "Failed" && value ? "text-red-500" : "text-brand-600 dark:text-teal-300"} />
            </div>
            <div className="mt-3 text-3xl font-semibold tabular-nums">{value ?? "—"}</div>
          </div>
        ))}
      </div>
      <div className="grid gap-5 xl:grid-cols-3">
        <section className="card min-w-0 xl:col-span-2">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold">Recent documents</h2>
            <Link className="flex items-center gap-1 text-sm text-brand-600 dark:text-teal-300" to="/documents">Open library <ArrowUpRight size={15}/></Link>
          </div>
          {docs.data && !recent.length && <p className="text-sm">Upload a PDF in the library to get started.</p>}
          <ul className="divide-y divide-slate-100 dark:divide-slate-700">
            {recent.map(doc => (
              <li key={doc.id} className="flex flex-wrap items-center gap-3 py-4 text-sm">
                <span className="rounded bg-orange-50 px-2 py-1 text-xs font-semibold text-orange-800">PDF</span>
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium" title={doc.filename}>{doc.filename}</div>
                  <div className="truncate text-xs text-slate-500 dark:text-slate-300">{cols.data?.find(c => c.id === doc.collection_id)?.name}</div>
                </div>
                <span className="text-xs tabular-nums">{doc.page_count} pages</span>
              </li>
            ))}
          </ul>
        </section>
        <section className="card">
          <h2 className="font-semibold">Latest evaluation</h2>
          {latest ? <>
            <p className="mt-3 text-sm">{latest.questions_evaluated} of {latest.questions_total} questions evaluated</p>
            <p className="mt-6 text-xs font-semibold uppercase tracking-wide">Recall @ 3</p>
            {Object.entries(latest.modes ?? {}).map(([mode, metrics]) => {
              const score = metrics["recall@3"];
              if (metrics.status || score == null) return null;
              return <div key={mode} className="mt-4">
                <div className="mb-1 flex justify-between text-sm">
                  <span className="capitalize">{mode.replace("_", " + ")}</span>
                  <span className="tabular-nums">{(score * 100).toFixed(1)}%</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700">
                  <div className="h-full rounded-full bg-brand-500 dark:bg-teal-300" style={{ width: score * 100 + "%" }} />
                </div>
              </div>;
            })}
            <p className="mt-5 break-words text-xs text-slate-500 dark:text-slate-300">{latest.embedder}</p>
          </> : evals.data && <p className="mt-3 text-sm">No evaluation has been run yet.</p>}
          <Link className="mt-5 flex items-center gap-1 text-sm text-brand-600 dark:text-teal-300" to="/evaluation">Open evaluation <ArrowUpRight size={15} /></Link>
        </section>
      </div>
    </div>
  );
}
