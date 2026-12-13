import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, post, tokenStore, type User } from "./api";

interface AuthCtx { user: User | null; loading: boolean; login(e: string, p: string): Promise<void>; logout(): void }
const Ctx = createContext<AuthCtx>(null as unknown as AuthCtx);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: ReactNode }) {
  const cache = useQueryClient();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!tokenStore.get()) { setLoading(false); return; }
    api<User>("/auth/me").then(setUser).catch(() => tokenStore.set(null)).finally(() => setLoading(false));
  }, []);
  const login = async (email: string, password: string) => {
    const t = await post<{ access_token: string }>("/auth/login", { email, password });
    cache.clear();
    tokenStore.set(t.access_token);
    setUser(await api<User>("/auth/me"));
  };
  const logout = () => { tokenStore.set(null); cache.clear(); setUser(null); };
  return <Ctx.Provider value={{ user, loading, login, logout }}>{children}</Ctx.Provider>;
}
