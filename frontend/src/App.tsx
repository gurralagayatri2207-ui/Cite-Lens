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
      <aside className="sticky top-0 flex h-dvh w-16 shrink-0 flex-col overflow-y-auto bg-[#102f30] px-2 py-6 text-[#d1e4df] md:w-60 md:px-4">
        <div className="mb-9 flex items-center gap-3 px-2 text-2xl font-semibold tracking-tight text-white">
          <img src="/mark.svg" alt="" width="32" height="32" />
          <span className="sr-only md:not-sr-only">CiteLens</span>
        </div>
        <nav className="space-y-1" aria-label="Main">
          {NAV.filter((n) => !n.admin || user.role === "ADMIN").map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}
              title={label}
              className={({ isActive }) => `flex items-center justify-center gap-3 rounded-lg px-3 py-3 text-sm md:justify-start ${isActive ? "bg-[#98ebcc] font-semibold text-[#102f30]" : "hover:bg-white/10"}`}>
              <Icon size={18} /><span className="sr-only md:not-sr-only">{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto border-t border-white/15 pt-5 text-sm">
          <div className="hidden px-3 md:block">
            <div className="truncate font-medium text-white" title={user.email}>{user.name || user.email}</div>
            <div className="mb-3 text-xs capitalize text-[#a8c8c0]">{user.role.toLowerCase()}</div>
          </div>
          <button className="flex w-full items-center justify-center gap-3 rounded-lg px-3 py-2 hover:bg-white/10 md:justify-start" title="Sign out" onClick={logout}>
            <LogOut size={17} /><span className="sr-only md:not-sr-only">Sign out</span>
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-4 py-6 lg:px-10">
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
