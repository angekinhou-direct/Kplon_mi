import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { ApiEnvelope, User } from "@/api/types";
import { LOGOUT_EVENT, clearSession, core, getToken, setToken } from "@/api/session";

interface AuthState {
  user: User | null;
  loading: boolean;
  isAdmin: boolean;
  isMentor: boolean;
  /** Enregistre le token reçu après connexion/inscription puis charge le profil. */
  signIn: (token: string, remember?: boolean) => Promise<void>;
  signOut: () => void;
  reload: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(!!getToken());

  const reload = useCallback(async () => {
    if (!getToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const r = await core.post<ApiEnvelope<User>>("user/me");
      setUser(r.data);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const signIn = useCallback(
    async (token: string, remember = true) => {
      setToken(token, remember);
      setLoading(true);
      await reload();
    },
    [reload]
  );

  const signOut = useCallback(() => {
    clearSession();
    setUser(null);
  }, []);

  useEffect(() => {
    reload();
    const onLogout = () => setUser(null);
    window.addEventListener(LOGOUT_EVENT, onLogout);
    return () => window.removeEventListener(LOGOUT_EVENT, onLogout);
  }, [reload]);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      isAdmin: user?.acount_type === "admin",
      isMentor: user?.acount_type === "mentor",
      signIn,
      signOut,
      reload,
    }),
    [user, loading, signIn, signOut, reload]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth doit être utilisé dans <AuthProvider>");
  return v;
}
