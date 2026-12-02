import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, post, type User } from "../api";

export default function Admin() {
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["users"], queryFn: () => api<User[]>("/admin/users") });
  const stats = useQuery({ queryKey: ["stats"], queryFn: () => api<Record<string, unknown>>("/admin/stats") });
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => api<{ id: string; action: string; user_id: string | null; created_at: string }[]>("/admin/audit?limit=25") });
  const [f, setF] = useState({ email: "", name: "", password: "", role: "VIEWER" });
  const [err, setErr] = useState<string | null>(null);
  const create = useMutation({ mutationFn: () => post("/admin/users", f), onSuccess: () => { setErr(null); setF({ email: "", name: "", password: "", role: "VIEWER" }); qc.invalidateQueries({ queryKey: ["users"] }); }, onError: (e: Error) => setErr(e.message) });
  const patch = useMutation({ mutationFn: (v: { id: string; body: object }) => api(`/admin/users/${v.id}`, { method: "PATCH", body: JSON.stringify(v.body) }), onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }), onError: (e: Error) => setErr(e.message) });
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Administration</h1>
      <section className="card"><h2 className="mb-2 font-medium">System</h2><pre className="overflow-x-auto text-xs">{JSON.stringify(stats.data ?? {}, null, 2)}</pre></section>
      <section className="space-y-2"><h2 className="font-medium">Users</h2>
        <form className="card grid gap-2 sm:grid-cols-5" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
          <input className="input" aria-label="Email" placeholder="email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
          <input className="input" aria-label="Name" placeholder="name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <input className="input" aria-label="Password" placeholder="password (10+ chars)" type="password" minLength={10} required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
          <select className="input" aria-label="Role" value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}><option>VIEWER</option><option>ANALYST</option><option>ADMIN</option></select>
          <button className="btn justify-center">Add user</button></form>
        {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
        <div className="card overflow-x-auto p-0"><table className="w-full"><thead><tr><th className="th">Email</th><th className="th">Role</th><th className="th">Active</th></tr></thead>
          <tbody>{users.data?.map((u) => (<tr key={u.id} className="border-t border-slate-100 dark:border-slate-700"><td className="td">{u.email}</td>
            <td className="td"><select className="input w-auto py-1" aria-label={`Role for ${u.email}`} value={u.role} onChange={(e) => patch.mutate({ id: u.id, body: { role: e.target.value } })}><option>VIEWER</option><option>ANALYST</option><option>ADMIN</option></select></td>
            <td className="td"><input type="checkbox" aria-label={`Active ${u.email}`} checked={u.is_active} onChange={(e) => patch.mutate({ id: u.id, body: { is_active: e.target.checked } })} /></td></tr>))}</tbody></table></div></section>
      <section className="card"><h2 className="mb-2 font-medium">Recent audit events</h2><ul className="space-y-1 text-xs">{audit.data?.map((a) => <li key={a.id}>{a.created_at.slice(0, 19)} · {a.action} · {a.user_id?.slice(0, 6) ?? "anon"}</li>)}</ul></section>
    </div>
  );
}
