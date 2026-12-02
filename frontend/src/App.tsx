import { BarChart3, Boxes, FileText, LayoutDashboard, LogOut, MessageSquare, Settings as Cog, Shield } from "lucide-react";
import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Admin from "./pages/Admin";
import Chat from "./pages/Chat";
import Collections from "./pages/Collections";
import Documents from "./pages/Documents";
import Evaluation from "./pages/Evaluation";
import Login from "./pages/Login";
import Overview from "./pages/Overview";
import SettingsPage from "./pages/Settings";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/chat", label: "AI Chat", icon: MessageSquare },
  { to: "/documents", label: "Document Library", icon: FileText },
  { to: "/collections", label: "Collections", icon: Boxes },
  { to: "/evaluation", label: "Evaluation", icon: BarChart3 },
  { to: "/admin", label: "Administration", icon: Shield, admin: true },
  { to: "/settings", label: "Settings", icon: Cog },
];

export default function App() {
  const { user, loading, logout } = useAuth();
  if (loading) return <div className="p-8 text-sm text-slate-500">Loading…</div>;
  if (!user) return <Login />;
  return (
    <div className="flex min-h-screen">
      <aside className="w-60 shrink-0 border-r border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-800">
        <div className="mb-4 px-2 text-lg font-semibold">AtlasRAG</div>
        <nav className="space-y-1" aria-label="Main">
          {NAV.filter((n) => !n.admin || user.role === "ADMIN").map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) => `flex items-center gap-2 rounded-md px-2 py-2 text-sm ${isActive ? "bg-brand-50 font-medium text-brand-700 dark:bg-slate-700 dark:text-white" : "hover:bg-slate-100 dark:hover:bg-slate-700"}`}>
              <Icon size={16} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-6 border-t border-slate-200 px-2 pt-3 text-xs text-slate-500 dark:border-slate-700">
          <div className="truncate">{user.email}</div>
          <div className="mb-2">{user.role}</div>
          <button className="btn-ghost w-full justify-center" onClick={logout}><LogOut size={14} />Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-6">
        <Routes>
          <Route path="/" element={<Overview />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/documents" element={<Documents />} />
          <Route path="/collections" element={<Collections />} />
          <Route path="/evaluation" element={<Evaluation />} />
          <Route path="/admin" element={user.role === "ADMIN" ? <Admin /> : <Navigate to="/" />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}
