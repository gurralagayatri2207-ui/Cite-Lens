import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, FileText, Send } from "lucide-react";
import { useRef, useState } from "react";
import { api, post, type ChatReply, type Citation, type Collection } from "../api";

interface Turn { q: string; reply?: ChatReply; error?: string }

export function CitationList({ citations }: { citations: Citation[] }) {
  return (
    <ul className="mt-2 space-y-1" aria-label="Citations">
      {citations.map((c) => (
        <li key={c.marker} className="rounded border border-slate-200 p-2 text-xs dark:border-slate-700">
          <div className="flex items-center gap-1 font-medium"><FileText size={12} />[{c.marker}] {c.document_name} · page {c.page}{c.section ? ` · ${c.section}` : ""}</div>
          <p className="mt-1 text-slate-600 dark:text-slate-400">“{c.quote}”</p>
        </li>
      ))}
    </ul>
  );
}

export default function Chat() {
  const cols = useQuery({ queryKey: ["collections"], queryFn: () => api<Collection[]>("/collections") });
  const [sel, setSel] = useState<string>("");
  const [mode, setMode] = useState("hybrid");
  const [topK, setTopK] = useState(5);
  const ready = useQuery({ queryKey: ["ready"], queryFn: () => api<{ reranker?: string }>("/health/ready") });
  const [rerank, setRerank] = useState(true);
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const convo = useRef<string | undefined>(undefined);
  const ask = useMutation({
    mutationFn: (question: string) => post<ChatReply>("/chat", {
      question, mode, top_k: topK, rerank: Boolean(ready.data?.reranker && rerank), conversation_id: convo.current, collection_ids: sel ? [sel] : undefined }),
    onSuccess: (r, question) => { convo.current = r.conversation_id; setTurns((t) => t.map((x) => (x.q === question && !x.reply && !x.error ? { ...x, reply: r } : x))); },
    onError: (e: Error, question) => setTurns((t) => t.map((x) => (x.q === question && !x.reply && !x.error ? { ...x, error: e.message } : x))),
  });
  const send = () => {
    const question = q.trim();
    if (!question || ask.isPending) return;
    setTurns((t) => [...t, { q: question }]);
    setQ("");
    ask.mutate(question);
  };
  return (
    <div className="mx-auto flex h-[calc(100vh-3rem)] max-w-3xl flex-col">
      <header className="mb-3 flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-xl font-semibold">AI Chat</h1>
        <select aria-label="Collection" disabled={ask.isPending} className="input w-auto" value={sel} onChange={(e) => { setSel(e.target.value); setTurns([]); convo.current = undefined; }}>
          <option value="">All my collections</option>
          {cols.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select aria-label="Retrieval mode" className="input w-auto" value={mode} onChange={(e) => setMode(e.target.value)}>
          <option value="hybrid">Hybrid</option><option value="dense">Dense</option><option value="sparse">Sparse</option>
        </select>
        <label className="text-sm">Top K <select aria-label="Top K" value={topK} onChange={e => setTopK(Number(e.target.value))}>
          {[1,3,5,10,20].map(k => <option key={k}>{k}</option>)}
        </select></label>
        {ready.data?.reranker && <label className="text-sm"><input type="checkbox" checked={rerank} onChange={e => setRerank(e.target.checked)} /> Rerank</label>}
      </header>
      <div className="flex-1 space-y-4 overflow-y-auto" aria-live="polite">
        {turns.length === 0 && <p className="text-sm text-slate-500">Ask a question about your documents. Answers are cited to document pages; unsupported questions are declined.</p>}
        {turns.map((t, i) => (
          <div key={i} className="space-y-2">
            <div className="ml-auto w-fit max-w-[85%] rounded-lg bg-brand-600 px-3 py-2 text-sm text-white">{t.q}</div>
            <div className="card max-w-[92%] text-sm">
              {!t.reply && !t.error && <span className="text-slate-500">Searching documents…</span>}
              {t.error && <span role="alert" className="text-red-600">{t.error}</span>}
              {t.reply && (<>
                {t.reply.abstained && <div className="mb-1 flex items-center gap-1 text-amber-600"><AlertTriangle size={14} />Not answered</div>}
                <AnswerText reply={t.reply} />
                {t.reply.citations.length > 0 && <CitationList citations={t.reply.citations} />}
                <div className="mt-2 text-xs text-slate-500">{t.reply.latency_ms} ms · {t.reply.llm}{t.reply.reason ? ` · ${t.reply.reason}` : ""}</div>
              </>)}
            </div>
          </div>
        ))}
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <input className="input" aria-label="Question" placeholder="Ask about your documents…" value={q} onChange={(e) => setQ(e.target.value)} maxLength={2000} />
        <button className="btn" disabled={ask.isPending || !q.trim()}><Send size={16} />Send</button>
      </form>
    </div>
  );
}

export function AnswerText({reply}: {reply: ChatReply}) {
  return <>
    {reply.warnings.map(w => <p key={w} role="alert" className="text-amber-700">{w}</p>)}
    <p>{reply.answer}</p>
  </>;
}
