import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { useUnread } from "@/context/UnreadContext";
import { confetti } from "@/components/confetti";
import { useHotkeys } from "@/hooks/useHotkeys";
import { ensureUsers, userName, useUsers, cacheUsers, getUser } from "@/api/usersCache";
import { errMsg } from "@/api/format";
import type { Conversation, Group, GroupDetail, PublicUser } from "@/api/types";
import Avatar from "@/components/Avatar";
import ConfirmDialog from "@/components/ConfirmDialog";
import Modal from "@/components/Modal";
import { Alert, Loading, Tabs } from "@/components/Ui";
import ChatPane from "./ChatPane";
import HubPane from "./HubPane";
import Sidebar from "./Sidebar";
import { keyOf, type PaneTab, type Selection } from "./Conversations.types";
import { communityLabel, findAdmin, groupDetail, leaveConversation, leaveGroup, listConversations, listGroups, openConversation, renameGroup, searchUsers, sendFiles } from "./Conversations.utils";
import { useChat } from "./useChat";
import "./Conversations.css";

export default function Conversations() {
  const { user: me, isAdmin } = useAuth();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const { success, error: toastError, toast } = useToast();
  const unreadCtx = useUnread();

  const [groups, setGroups] = useState<Group[]>([]);
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<Selection | null>(null);
  const [tab, setTab] = useState<PaneTab>("chat");
  const [detail, setDetail] = useState<GroupDetail | null>(null);
  const [members, setMembers] = useState(false);
  const [filter, setFilter] = useState("");
  const [people, setPeople] = useState<PublicUser[]>([]);
  const [searching, setSearching] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [leave, setLeave] = useState(false);
  const [rename, setRename] = useState<string | null>(null);
  const composerRef = useRef<HTMLTextAreaElement>(null);

  const reloadLists = useCallback(async () => {
    try {
      const [g, c] = await Promise.all([listGroups(), listConversations()]);
      setGroups(g.data); setConvs(c.data);
      await ensureUsers(c.data.map((x) => x.peer_id ?? (x.sender_id === me?.id ? x.receiver_id : x.sender_id)));
    } catch (e) { setError(errMsg(e)); } finally { setReady(true); }
  }, [me?.id]);
  useEffect(() => { reloadLists(); }, [reloadLists]);

  // sélection depuis l'URL (?g=ID ou ?c=ID)
  useEffect(() => {
    const g = params.get("g"), c = params.get("c");
    if (g) setSelected({ kind: "group", id: Number(g) });
    else if (c) setSelected({ kind: "conv", id: Number(c) });
  }, [params]);

  const chat = useChat({
    me: me!, selected,
    onUnknownConversation: reloadLists,
    onNotification: (ev, data) => { if (ev === "mentor_joined") { toast("Un mentor a rejoint un groupe 🎉"); confetti(90); reloadLists(); if (data && selected?.kind === "group") chat.reloadKey(selected); } },
    onError: (m) => toastError(m),
    initialUnread: unreadCtx.counts, onUnreadChange: unreadCtx.setCounts,
  });

  const select = useCallback((s: Selection | null) => {
    setSelected(s); setTab("chat"); setMembers(false);
    setParams(s ? { [s.kind === "group" ? "g" : "c"]: String(s.id) } : {}, { replace: true });
  }, [setParams]);

  // détail du groupe sélectionné (mentor + membres)
  const group = selected?.kind === "group" ? groups.find((g) => g.id === selected.id) ?? null : null;
  const conv = selected?.kind === "conv" ? convs.find((c) => c.id === selected.id) ?? null : null;
  useEffect(() => {
    setDetail(null);
    if (!selected || selected.kind !== "group") return;
    groupDetail(selected.id).then((r) => { setDetail(r.data); cacheUsers([...(r.data.mentor ? [r.data.mentor] : []), ...r.data.members]); }).catch(() => {});
  }, [selected?.kind, selected?.id]); // eslint-disable-line

  // profils des expéditeurs affichés
  useUsers(chat.messages.map((m) => m.sender_id));

  // recherche de personnes (avec délai)
  useEffect(() => {
    const q = filter.trim();
    if (q.length < 2) return setPeople([]);
    setSearching(true);
    const t = setTimeout(() => searchUsers(q).then((r) => { setPeople(r.data); cacheUsers(r.data); }).catch(() => setPeople([])).finally(() => setSearching(false)), 300);
    return () => clearTimeout(t);
  }, [filter]);

  const startWith = async (userId: number) => {
    try {
      const r = await openConversation(userId);
      await reloadLists();
      setFilter("");
      select({ kind: "conv", id: r.data.id });
    } catch (e) { toastError(errMsg(e)); }
  };
  const writeAdmin = async () => {
    try { const r = await findAdmin(); const a = r.data[0]; a ? startWith(a.id) : toastError("Aucun administrateur trouvé."); } catch (e) { toastError(errMsg(e)); }
  };

  const receivers = useMemo(() => {
    if (!me) return [];
    if (selected?.kind === "conv" && conv) return [conv.sender_id === me.id ? conv.receiver_id : conv.sender_id];
    const ids = [...(detail?.members.map((m) => m.id) ?? []), ...(detail?.mentor ? [detail.mentor.id] : [])];
    return ids.filter((i) => i !== me.id);
  }, [selected?.kind, conv, detail, me]);

  const onFiles = async (files: File[]) => {
    if (!selected || !files.length) return;
    setUploading(true);
    try { await sendFiles(selected, files, receivers); success("Fichier envoyé ✅"); }
    catch (e) { toastError(errMsg(e)); } finally { setUploading(false); }
  };

  const doLeave = async () => {
    if (!selected) return;
    try {
      selected.kind === "group" ? await leaveGroup(selected.id) : await leaveConversation(selected.id);
      setLeave(false); select(null); reloadLists();
    } catch (e) { toastError(errMsg(e)); setLeave(false); }
  };
  const doRename = async () => {
    if (!group || rename == null) return;
    try { await renameGroup(group.id, rename); setRename(null); reloadLists(); success("Groupe renommé"); } catch (e) { toastError(errMsg(e)); }
  };

  // raccourcis : Alt+↑/↓ (changer), Alt+M (écrire), Alt+H (discussion/hub)
  const order = useMemo(() => [...groups.map((g): Selection => ({ kind: "group", id: g.id })), ...convs.map((c): Selection => ({ kind: "conv", id: c.id }))], [groups, convs]);
  const step = (d: 1 | -1) => {
    if (!order.length) return;
    const i = selected ? order.findIndex((o) => keyOf(o) === keyOf(selected)) : -1;
    select(order[(i + d + order.length) % order.length]);
  };
  useHotkeys({ "alt+arrowup": () => step(-1), "alt+arrowdown": () => step(1), "alt+m": () => composerRef.current?.focus(), "alt+h": () => selected && setTab((t) => (t === "chat" ? "hub" : "chat")) });

  if (!me) return null;
  if (!ready) return <Loading variant="chatshell" />;

  const peer = conv ? (conv.sender_id === me.id ? conv.receiver_id : conv.sender_id) : null;
  const canManage = !!group && !group.is_community && (isAdmin || group.mentor_id === me.id);
  const netOk = selected?.kind === "conv" ? chat.status.conv === "open" : chat.status.group === "open";
  const title = group ? group.name : peer != null ? userName(peer) : "";
  const sub = group ? communityLabel(group) ?? `${group.n_member} bachelier${group.n_member > 1 ? "s" : ""}${detail?.mentor ? ` · mentor : ${detail.mentor.username}` : group.mentor_id == null ? " · sans mentor" : ""}` : "Message privé";

  return (
    <div className={`chat-shell ${selected ? "has-selection" : ""}`}>
      <Sidebar groups={groups} convs={convs} selected={selected} unread={chat.unread} filter={filter} onFilter={setFilter} onSelect={select}
        people={people} searching={searching} onPickPerson={(u) => startWith(u.id)} onWriteAdmin={writeAdmin} meId={me.id} isAdmin={isAdmin} />

      <section className="chat-main">
        {error && <Alert>{error}</Alert>}
        {!selected || (!group && !conv) ? (
          <div className="chat-empty"><div className="center"><div className="chat-empty-icon">💬</div><h2>Choisis une conversation</h2><p className="muted">Alt+↑ / Alt+↓ pour naviguer · <kbd>?</kbd> pour les raccourcis</p></div></div>
        ) : (
          <>
            <header className="chat-head">
              <button className="btn btn-icon btn-ghost chat-back" onClick={() => select(null)} aria-label="Retour">←</button>
              {group ? <span className="group-icon">{group.is_community ? "🌐" : "👥"}</span> : <Avatar path={peer != null ? getUser(peer)?.profile_path : undefined} name={title} />}
              <div className="grow"><h2 className="truncate">{peer != null ? <Link to={`/profile/${peer}`}>{title}</Link> : title}</h2><div className="chat-sub muted xs"><span className={`dot ${netOk ? "dot-ok" : "dot-warn"}`} />{netOk ? "En ligne" : "Reconnexion…"} · {sub}</div></div>
              {group && !group.is_community && <button className="btn btn-sm head-btn" onClick={() => setMembers((v) => !v)} aria-label="Membres" title="Membres">👥<span className="btn-label">Membres</span></button>}
              {canManage && <button className="btn btn-sm btn-ghost head-btn" onClick={() => setRename(group!.name)} title="Renommer" aria-label="Renommer">✏️</button>}
              {!(group?.is_community) && !(isAdmin && group) && <button className="btn btn-sm btn-ghost head-btn" onClick={() => setLeave(true)} title="Quitter" aria-label="Quitter">🚪</button>}
            </header>
            <div className="chat-tabs"><Tabs tabs={[{ id: "chat" as PaneTab, label: "💬 Discussion" }, { id: "hub" as PaneTab, label: group ? "📚 Hub" : "📎 Fichiers" }]} value={tab} onChange={setTab} /></div>
            <div className="chat-body">
              {tab === "hub" && selected ? <HubPane key={keyOf(selected)} sel={selected} me={me} /> : (
                <ChatPane key={selected ? keyOf(selected) : "none"} messages={chat.messages} pending={chat.pending} meId={me.id} loading={chat.loading} error={chat.loadError} netOk={netOk}
                  onSend={chat.send} onRetry={chat.retry} onDiscard={chat.discard} onFiles={onFiles} uploading={uploading} composerRef={composerRef} isGroup={!!group} />
              )}
              {members && group && (
                <aside className="members-panel" aria-label="Membres">
                  <div className="row-between mb-2"><h3 className="mb-0">Membres</h3><button className="btn btn-icon btn-ghost btn-sm" onClick={() => setMembers(false)}>✕</button></div>
                  {!detail ? <Loading variant="list" /> : <div className="stack-sm">
                    {detail.mentor && <Link to={`/profile/${detail.mentor.id}`} className="row"><Avatar path={detail.mentor.profile_path} name={detail.mentor.username} size="sm" /><span><strong>{detail.mentor.username}</strong><br /><span className="muted xs">Mentor</span></span></Link>}
                    {detail.members.map((m) => <Link key={m.id} to={`/profile/${m.id}`} className="row"><Avatar path={m.profile_path} name={m.username} size="sm" /><span>{m.username}<br /><span className="muted xs">{m.filiere}</span></span></Link>)}
                    {!detail.mentor && detail.members.length === 0 && <span className="muted small">Aucun membre.</span>}
                  </div>}
                </aside>
              )}
            </div>
          </>
        )}
      </section>

      <ConfirmDialog open={leave} danger title={group ? "Quitter ce groupe ?" : "Quitter cette conversation ?"} message={group ? "Tu ne verras plus ce groupe. Seul l'administrateur pourra t'y replacer." : "La conversation sera fermée pour toi. Elle est supprimée quand les deux personnes sont parties."} confirmLabel="Quitter" onConfirm={doLeave} onCancel={() => setLeave(false)} />
      <Modal open={rename != null} title="Renommer le groupe" onClose={() => setRename(null)} footer={<><button className="btn" onClick={() => setRename(null)}>Annuler</button><button className="btn btn-primary" onClick={doRename}>Enregistrer</button></>}>
        <input className="input" maxLength={60} value={rename ?? ""} onChange={(e) => setRename(e.target.value)} autoFocus />
      </Modal>
    </div>
  );
}
