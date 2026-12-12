import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Realtime, type WsEvent } from "@/realtime/socket";
import { keyOfMessage } from "@/pages/Conversations/Conversations.types";

type Counts = Record<string, number>;
interface UnreadState {
  counts: Counts; // non-lus par discussion (clé "g:12" ou "c:5")
  total: number; // somme, pour la pastille de la navigation
  setCounts: (c: Counts) => void;
}
const Ctx = createContext<UnreadState>({ counts: {}, total: 0, setCounts: () => {} });

/**
 * Compte les messages non lus dans toute l'appli (pastille « Messages » + titre de l'onglet).
 * Sur la page Conversations, c'est useChat qui compte et nous renvoie ses chiffres.
 * Ailleurs, on ouvre nous-mêmes les deux WebSockets pour continuer à compter.
 */
export function UnreadProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const [counts, setCounts] = useState<Counts>({});
  const onChat = pathname.startsWith("/conversations");

  useEffect(() => { if (!user) setCounts({}); }, [user]);

  useEffect(() => {
    if (!user || onChat) return;
    const handle = (ev: WsEvent) => {
      if (ev.type !== "message" || ev.data.sender_id === user.id) return;
      const key = keyOfMessage(ev.data);
      setCounts((c) => ({ ...c, [key]: (c[key] ?? 0) + 1 }));
    };
    const sockets = (["conv", "group"] as const).map((channel) => {
      const r = new Realtime(channel, handle, () => {});
      r.start();
      return r;
    });
    return () => sockets.forEach((r) => r.stop());
  }, [user, onChat]);

  const total = useMemo(() => Object.values(counts).reduce((a, b) => a + b, 0), [counts]);

  // (3) KPLON MI dans l'onglet du navigateur
  useEffect(() => {
    const base = document.title.replace(/^\(\d+\+?\) /, "");
    document.title = total ? `(${total > 99 ? "99+" : total}) ${base}` : base;
  }, [total]);

  const value = useMemo(() => ({ counts, total, setCounts }), [counts, total]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useUnread = () => useContext(Ctx);
