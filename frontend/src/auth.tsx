import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api, post, tokenStore, type User } from "./api";

interface AuthCtx { user: User | null; loading: boolean; login(e: string, p: string): Promise<void>; logout(): void }
const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!tokenStore.get()) { setLoading(false); return; }
    api<User>("/auth/me").then(setUser).catch(() => tokenStore.set(null)).finally(() => setLoading(false));
  }, []);
  const login = async (email: string, password: string) => {
    const t = await post<{ access_token: string }>("/auth/login", { email, password });
    tokenStore.set(t.access_token);
    setUser(await api<User>("/auth/me"));
  };
  const logout = () => { tokenStore.set(null); setUser(null); };
  return <Ctx.Provider value={{ user, loading, login, logout }}>{children}</Ctx.Provider>;
}
