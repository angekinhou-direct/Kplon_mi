import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import Avatar from "@/components/Avatar";
import FileCard from "@/components/FileCard";
import { Alert, Loading } from "@/components/Ui";
import { dayLabel, fmtTime, parseDate } from "@/api/format";
import type { Message, PublicUser } from "@/api/types";
import { getUser, userName } from "@/api/usersCache";
import { getConfig } from "@/config/config";
import { useToast } from "@/context/ToastContext";
import type { Pending } from "./Conversations.types";

interface Props {
  messages: Message[];
  pending: Pending[];
  meId: number;
  loading: boolean;
  error: string;
  netOk: boolean;
  onSend: (text: string) => void;
  onRetry: (id: string) => void;
  onDiscard: (id: string) => void;
  onFiles: (files: File[]) => void;
  uploading: boolean;
  composerRef: React.RefObject<HTMLTextAreaElement>;
  isGroup: boolean;
}

export default function ChatPane(p: Props) {
  const [text, setText] = useState("");
  const scroller = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  const last = p.messages[p.messages.length - 1]?.id;
  const { success } = useToast();
  const [atBottom, setAtBottom] = useState(true); // sinon : bouton « ↓ »
  const [fresh, setFresh] = useState(0); // messages reçus pendant qu'on lisait plus haut
  const [openId, setOpenId] = useState<number | null>(null); // message dont les actions sont ouvertes
  const prevLast = useRef(last);

  // Nouveau message d'un autre pendant qu'on est remonté : on le compte au lieu de tout faire défiler
  useEffect(() => {
    if (last === prevLast.current) return;
    prevLast.current = last;
    const m = p.messages[p.messages.length - 1];
    if (m && !stick.current && m.sender_id !== p.meId) setFresh((n) => n + 1);
  }, [last]); // eslint-disable-line react-hooks/exhaustive-deps

  // Zone de saisie qui grandit avec le texte (jusqu'à 140 px)
  useLayoutEffect(() => {
    const el = p.composerRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
  }, [text, p.composerRef]);

  const jump = () => scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });

  const copy = async (t: string) => {
    try { await navigator.clipboard.writeText(t); }
    catch {
      const ta = document.createElement("textarea");
      ta.value = t; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove();
    }
    success("Message copié 📋");
    setOpenId(null);
  };
  const cite = (m: Message) => {
    const who = m.sender_id === p.meId ? "moi" : userName(m.sender_id);
    const q = m.content.replace(/\s+/g, " ").trim();
    setText((t) => `> ${who} : ${q.length > 110 ? `${q.slice(0, 110)}…` : q}\n${t}`);
    setOpenId(null);
    p.composerRef.current?.focus();
  };
  // Une citation (« > Amina : … ») s'affiche comme un encadré au-dessus du message
  const body = (content: string) => {
    const q = /^> (.+)\n([\s\S]*)$/.exec(content);
    return q ? <><span className="quote">{q[1]}</span>{q[2]}</> : content;
  };

  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [last, p.pending.length, p.loading]);
  useEffect(() => { stick.current = true; }, [p.meId]);

  const submit = () => {
    if (!text.trim()) return;
    p.onSend(text);
    setText("");
    stick.current = true;
    setAtBottom(true);
  };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(); }
  };

  const rows: React.ReactNode[] = [];
  let prevDay = "";
  p.messages.forEach((m) => {
    const day = parseDate(m.created_at)?.toDateString() ?? "";
    if (day !== prevDay) { rows.push(<div key={`d${m.id}`} className="day-sep">{dayLabel(m.created_at)}</div>); prevDay = day; }
    const mine = m.sender_id === p.meId;
    const system = m.sender_id == null;
    const u: PublicUser | undefined = getUser(m.sender_id);
    rows.push(
      <div key={m.id} className={`msg ${mine ? "mine" : ""} ${system ? "system" : ""}`}>
        {!mine && !system && <Link to={`/profile/${m.sender_id}`} aria-label={`Profil de ${userName(m.sender_id)}`}><Avatar path={u?.profile_path} name={userName(m.sender_id)} size="sm" /></Link>}
        <div
          className={`bubble ${!system && !m.is_file ? "has-actions" : ""}`}
          {...(!system && !m.is_file ? {
            tabIndex: 0, "aria-expanded": openId === m.id,
            onClick: () => { if (!window.getSelection()?.toString()) setOpenId(openId === m.id ? null : m.id); },
            onKeyDown: (e: KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setOpenId(openId === m.id ? null : m.id); } },
          } : {})}
        >
          {system && <span className="who">{getConfig().projectName}</span>}
          {!mine && !system && p.isGroup && <span className="who">{userName(m.sender_id)}</span>}
          {m.is_file && m.path ? <FileCard kind="conv_group_doc" name={m.path} /> : body(m.content)}
          <span className="time">{fmtTime(m.created_at)}</span>
          {openId === m.id && (
            <span className="bubble-actions" onClick={(e) => e.stopPropagation()}>
              <button className="chip" onClick={() => copy(m.content)}>📋 Copier</button>
              <button className="chip" onClick={() => cite(m)}>↩︎ Citer</button>
            </span>
          )}
        </div>
      </div>
    );
  });

  return (
    <div className="chat-col">
      {!p.netOk && <div className="net-banner" role="status">Connexion perdue : tes messages partiront dès le retour du réseau.</div>}
      <div className="chat-scroll-wrap">
      <div className="chat-scroll" ref={scroller} onScroll={(e) => {
        const el = e.currentTarget;
        const near = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
        stick.current = near; setAtBottom(near);
        if (near) setFresh(0);
      }}>
        {p.loading && <Loading variant="chat" />}
        {p.error && <Alert>{p.error}</Alert>}
        {!p.loading && p.messages.length === 0 && p.pending.length === 0 && <div className="muted center m-auto">Aucun message. Lance la discussion 👋</div>}
        {rows}
        {p.pending.map((m) => (
          <div key={m.client_id} className={`msg mine pending ${m.status === "failed" ? "failed" : ""}`}>
            <div className="bubble">{m.content}</div>
            <div className="pending-note self-center">
              {m.status === "queued" && <span>⏳ En attente de connexion</span>}
              {m.status === "sent" && <span>Envoi…</span>}
              {m.status === "failed" && <><span className="text-danger">Échec</span><button className="btn btn-sm" onClick={() => p.onRetry(m.client_id)}>Réessayer</button><button className="btn btn-sm btn-ghost" onClick={() => p.onDiscard(m.client_id)}>✕</button></>}
            </div>
          </div>
        ))}
      </div>
      {!atBottom && (
        <button className={`jump-btn ${fresh ? "is-new" : ""}`} onClick={jump} aria-label={fresh ? `${fresh} nouveau${fresh > 1 ? "x" : ""} message${fresh > 1 ? "s" : ""}, aller en bas` : "Aller au dernier message"}>
          ↓{fresh > 0 && <span> {fresh} nouveau{fresh > 1 ? "x" : ""} message{fresh > 1 ? "s" : ""}</span>}
        </button>
      )}
      </div>
      <div className="composer">
        <label className="btn btn-icon" htmlFor="chat-file" title="Joindre un fichier" aria-label="Joindre un fichier">{p.uploading ? "…" : "📎"}</label>
        <input id="chat-file" className="sr-only" type="file" multiple disabled={p.uploading} onChange={(e) => { p.onFiles(Array.from(e.target.files ?? [])); e.target.value = ""; }} />
        <textarea ref={p.composerRef} className="textarea" rows={1} placeholder="Écrire un message…  (Entrée pour envoyer)" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKey} aria-label="Message" />
        <button className="btn btn-primary btn-icon" onClick={submit} disabled={!text.trim()} aria-label="Envoyer">➤</button>
      </div>
    </div>
  );
}
