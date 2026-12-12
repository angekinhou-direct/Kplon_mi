import { useCallback, useEffect, useRef, useState } from "react";
import type { Message, User } from "@/api/types";
import { Realtime, type WsEvent, type WsStatus } from "@/realtime/socket";
import { keyOf, keyOfMessage, type Pending, type Selection } from "./Conversations.types";
import { fetchMessages, uid } from "./Conversations.utils";

interface Options {
  me: User;
  selected: Selection | null;
  onUnknownConversation: () => void;
  onNotification: (event: string, data: Record<string, unknown>) => void;
  onError: (message: string) => void;
  /** Non-lus déjà comptés pendant que l'utilisateur était sur une autre page. */
  initialUnread?: Record<string, number>;
  /** Appelé à chaque changement (alimente la pastille de la navigation). */
  onUnreadChange?: (u: Record<string, number>) => void;
}

const merge = (list: Message[], add: Message[]) => {
  const byId = new Map(list.map((m) => [m.id, m]));
  add.forEach((m) => byId.set(m.id, m));
  return [...byId.values()].sort((a, b) => a.id - b.id);
};

/**
 * Toute la logique de messagerie : chargement, temps réel (2 WebSockets), file d'attente hors ligne,
 * rattrapage après coupure, compteur de non-lus.
 */
export function useChat({ me, selected, onUnknownConversation, onNotification, onError, initialUnread, onUnreadChange }: Options) {
  const [store, setStore] = useState<Record<string, Message[]>>({});
  const [pending, setPending] = useState<Pending[]>([]);
  const [unread, setUnread] = useState<Record<string, number>>(initialUnread ?? {});
  const [status, setStatus] = useState<Record<"conv" | "group", WsStatus>>({ conv: "connecting", group: "connecting" });
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState("");

  useEffect(() => { onUnreadChange?.(unread); }, [unread]); // eslint-disable-line react-hooks/exhaustive-deps

  const rt = useRef<{ conv?: Realtime; group?: Realtime }>({});
  const storeRef = useRef(store);
  storeRef.current = store;
  const pendingRef = useRef(pending);
  pendingRef.current = pending;
  const selKey = selected ? keyOf(selected) : null;
  const selKeyRef = useRef(selKey);
  selKeyRef.current = selKey;
  const cb = useRef({ onUnknownConversation, onNotification, onError });
  cb.current = { onUnknownConversation, onNotification, onError };

  const add = useCallback((key: string, msgs: Message[]) => {
    setStore((s) => ({ ...s, [key]: merge(s[key] ?? [], msgs) }));
  }, []);

  const flush = useCallback((channel: "conv" | "group") => {
    const r = rt.current[channel];
    if (!r) return;
    const kind = channel;
    setPending((list) =>
      list.map((p) => {
        if (p.kind !== kind || p.status === "failed") return p;
        const ok = r.send({
          type: "message", [kind === "group" ? "group_id" : "conversation_id"]: p.targetId,
          sender_id: me.id, content: p.content, client_id: p.client_id,
        });
        return ok ? { ...p, status: "sent" as const } : { ...p, status: "queued" as const };
      })
    );
  }, [me.id]);

  /** Après une coupure : récupère ce qui a été manqué et retire les envois déjà reçus par le serveur. */
  const catchUp = useCallback(async (channel: "conv" | "group") => {
    const kind = channel;
    const keys = Object.keys(storeRef.current).filter((k) => (kind === "group" ? k.startsWith("g:") : k.startsWith("c:")));
    for (const key of keys) {
      const list = storeRef.current[key] ?? [];
      const last = list.length ? list[list.length - 1].id : 0;
      try {
        const news = await fetchMessages({ kind, id: Number(key.slice(2)) }, last);
        if (!news.length) continue;
        add(key, news);
        setPending((p) =>
          p.filter((x) => !(x.key === key && news.some((m) => m.sender_id === me.id && m.content === x.content)))
        );
      } catch { /* on réessaiera à la prochaine reconnexion */ }
    }
  }, [add, me.id]);

  const handle = useCallback((ev: WsEvent) => {
    if (ev.type === "message") {
      const m = ev.data;
      const key = keyOfMessage(m);
      add(key, [m]);
      if (m.sender_id !== me.id && key !== selKeyRef.current) setUnread((u) => ({ ...u, [key]: (u[key] ?? 0) + 1 }));
      if (ev.channel === "conv" && !storeRef.current[key]) cb.current.onUnknownConversation();
    } else if (ev.type === "ack") {
      const p = pendingRef.current.find((x) => x.client_id === ev.client_id);
      if (p) {
        add(p.key, [{
          id: ev.message_id, content: p.content, source: p.kind === "group" ? "group" : "user", is_file: false, path: null,
          sender_id: me.id, receiver_ids: [], conversation_id: p.kind === "conv" ? p.targetId : null,
          group_id: p.kind === "group" ? p.targetId : null, created_at: ev.created_at, updated_at: ev.created_at,
        }]);
        setPending((l) => l.filter((x) => x.client_id !== ev.client_id));
      }
    } else if (ev.type === "error") {
      // l'erreur ne dit pas quel message : c'est le plus ancien envoyé sans accusé
      setPending((l) => {
        const i = l.findIndex((x) => x.status === "sent");
        return i < 0 ? l : l.map((x, j) => (j === i ? { ...x, status: "failed" as const } : x));
      });
      cb.current.onError(ev.message);
    } else if (ev.type === "notification") {
      cb.current.onNotification(ev.event, ev.data);
    }
  }, [add, me.id]);

  // --- connexions (une fois) ---
  useEffect(() => {
    (["conv", "group"] as const).forEach((channel) => {
      const r = new Realtime(channel, handle, (s) => {
        setStatus((st) => ({ ...st, [channel]: s }));
        if (s === "open") { flush(channel); catchUp(channel); }
        // coupure : ce qui était parti sans accusé repart au retour du réseau
        if (s === "closed") setPending((l) => l.map((p) => (p.kind === channel && p.status === "sent" ? { ...p, status: "queued" as const } : p)));
      });
      rt.current[channel] = r;
      r.start();
    });
    return () => { rt.current.conv?.stop(); rt.current.group?.stop(); rt.current = {}; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [me.id]);

  // --- chargement de la sélection ---
  useEffect(() => {
    if (!selected || !selKey) return;
    setUnread((u) => (u[selKey] ? { ...u, [selKey]: 0 } : u));
    if (storeRef.current[selKey]) return;
    let cancelled = false;
    setLoading(true); setLoadError("");
    fetchMessages(selected)
      .then((m) => !cancelled && add(selKey, m))
      .catch((e) => !cancelled && setLoadError(e?.message ?? "Chargement impossible."))
      .finally(() => !cancelled && setLoading(false));
    return () => { cancelled = true; };
  }, [selKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const send = useCallback((text: string) => {
    if (!selected || !selKey || !text.trim()) return;
    const p: Pending = { client_id: uid(), key: selKey, kind: selected.kind, targetId: selected.id, content: text.trim(), status: "queued", at: new Date().toISOString() };
    setPending((l) => [...l, p]);
    const r = rt.current[selected.kind];
    const ok = r?.send({
      type: "message", [selected.kind === "group" ? "group_id" : "conversation_id"]: selected.id,
      sender_id: me.id, content: p.content, client_id: p.client_id,
    });
    if (ok) setPending((l) => l.map((x) => (x.client_id === p.client_id ? { ...x, status: "sent" as const } : x)));
  }, [selected, selKey, me.id]);

  const retry = useCallback((clientId: string) => {
    setPending((l) => l.map((p) => (p.client_id === clientId ? { ...p, status: "queued" as const } : p)));
    setTimeout(() => { const p = pendingRef.current.find((x) => x.client_id === clientId); if (p) flush(p.kind); }, 0);
  }, [flush]);

  const discard = useCallback((clientId: string) => setPending((l) => l.filter((p) => p.client_id !== clientId)), []);
  const reloadKey = useCallback(async (sel: Selection) => { try { add(keyOf(sel), await fetchMessages(sel)); } catch { /* ignoré */ } }, [add]);

  return {
    messages: selKey ? store[selKey] ?? [] : [],
    pending: pending.filter((p) => p.key === selKey),
    unread, status, loading, loadError, send, retry, discard, reloadKey, lastMessageOf: (k: string) => store[k]?.[store[k].length - 1],
  };
}
