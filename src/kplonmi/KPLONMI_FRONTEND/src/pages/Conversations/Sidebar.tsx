import Avatar from "@/components/Avatar";
import type { Conversation, Group, PublicUser } from "@/api/types";
import { userName, getUser } from "@/api/usersCache";
import { keyOf, type Selection } from "./Conversations.types";

interface Props {
  groups: Group[];
  convs: Conversation[];
  selected: Selection | null;
  unread: Record<string, number>;
  filter: string;
  onFilter: (s: string) => void;
  onSelect: (s: Selection) => void;
  people: PublicUser[];
  searching: boolean;
  onPickPerson: (u: PublicUser) => void;
  onWriteAdmin: () => void;
  meId: number;
  isAdmin: boolean;
}

const Badge = ({ n }: { n?: number }) => (n ? <span className="side-badge">{n > 99 ? "99+" : n}</span> : null);

export default function Sidebar(p: Props) {
  const f = p.filter.trim().toLowerCase();
  const peerId = (c: Conversation) => c.peer_id ?? (c.sender_id === p.meId ? c.receiver_id : c.sender_id);
  const groups = p.groups.filter((g) => !f || g.name.toLowerCase().includes(f));
  const mentoring = groups.filter((g) => !g.is_community);
  const communities = groups.filter((g) => g.is_community);
  const convs = p.convs.filter((c) => !f || userName(peerId(c)).toLowerCase().includes(f));
  const isSel = (kind: Selection["kind"], id: number) => p.selected?.kind === kind && p.selected.id === id;

  const groupRow = (g: Group) => (
    <button key={g.id} className={`side-item ${isSel("group", g.id) ? "is-active" : ""}`} onClick={() => p.onSelect({ kind: "group", id: g.id })}>
      <span className="group-icon" aria-hidden>{g.name.slice(0, 1).toUpperCase()}</span>
      <span className="grow"><span className="truncate strong block">{g.name}</span><span className="muted xs">{g.is_community ? "Communauté" : `${g.n_member} bachelier${g.n_member > 1 ? "s" : ""}`}</span></span>
      <Badge n={p.unread[keyOf({ kind: "group", id: g.id })]} />
    </button>
  );

  return (
    <aside className="chat-side" aria-label="Conversations">
      <div className="chat-side-head">
        <input data-search className="input" type="search" placeholder="Chercher un groupe ou une personne…  ( / )" value={p.filter} onChange={(e) => p.onFilter(e.target.value)} />
        {!p.isAdmin && <button className="btn btn-sm btn-soft" onClick={p.onWriteAdmin}>Écrire à l'administrateur</button>}
      </div>
      <div className="chat-side-body">
        {f.length >= 2 && (
          <>
            <div className="side-title">Personnes {p.searching && "…"}</div>
            {p.people.filter((u) => u.id !== p.meId).map((u) => (
              <button key={u.id} className="side-item" onClick={() => p.onPickPerson(u)}>
                <Avatar path={u.profile_path} name={u.username} />
                <span className="grow"><span className="truncate strong block">{u.username}</span><span className="muted xs">{u.filiere}</span></span>
                <span className="muted xs">Écrire</span>
              </button>
            ))}
            {!p.searching && p.people.filter((u) => u.id !== p.meId).length === 0 && <div className="muted small px-3">Aucune personne trouvée.</div>}
          </>
        )}
        {mentoring.length > 0 && <div className="side-title">Mes groupes</div>}
        {mentoring.map(groupRow)}
        {communities.length > 0 && <div className="side-title">Communautés</div>}
        {communities.map(groupRow)}
        <div className="side-title">Messages privés</div>
        {convs.length === 0 && <div className="muted small px-3 pb-3">Aucune conversation. Cherche quelqu'un ci-dessus.</div>}
        {convs.map((c) => {
          const id = peerId(c);
          const u = getUser(id);
          return (
            <button key={c.id} className={`side-item ${isSel("conv", c.id) ? "is-active" : ""}`} onClick={() => p.onSelect({ kind: "conv", id: c.id })}>
              <Avatar path={u?.profile_path} name={userName(id)} />
              <span className="grow truncate strong">{userName(id)}</span>
              <Badge n={p.unread[keyOf({ kind: "conv", id: c.id })]} />
            </button>
          );
        })}
      </div>
    </aside>
  );
}
