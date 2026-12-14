import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useToast } from "@/context/ToastContext";
import { errMsg } from "@/api/format";
import type { Group, GroupDetail, PublicUser, User } from "@/api/types";
import Avatar from "@/components/Avatar";
import ConfirmDialog from "@/components/ConfirmDialog";
import Modal from "@/components/Modal";
import { Alert, Badge, EmptyState, Loading } from "@/components/Ui";
import type { GroupKind } from "./Admin.types";
import { addMentor, addUsers, createGroup, deleteGroup, getGroupDetail, groupKindLabel, listAllGroups, listUsers, moveUser, removeUsers, renameGroup } from "./Admin.utils";

interface GroupsTabProps {
  initialManageGroupId?: number | null;
  onManagedGroupOpened?: () => void;
}

export default function GroupsTab({ initialManageGroupId, onManagedGroupOpened }: GroupsTabProps = {}) {
  const { success, error: toastError } = useToast();
  const [groups, setGroups] = useState<Group[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);

  const [create, setCreate] = useState(false);
  const [cName, setCName] = useState("");
  const [cKind, setCKind] = useState<GroupKind>("mentoring");
  const [cMentor, setCMentor] = useState("");
  const [del, setDel] = useState<Group | null>(null);
  const [manage, setManage] = useState<Group | null>(null);
  const [detail, setDetail] = useState<GroupDetail | null>(null);
  const [addId, setAddId] = useState("");
  const [mentorId, setMentorId] = useState("");
  const [moveTo, setMoveTo] = useState<Record<number, string>>({});
  const [newName, setNewName] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listAllGroups(), listUsers()]).then(([g, u]) => { setGroups(g.data); setUsers(u.data); }).catch((e) => setErr(errMsg(e))).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const mentors = users.filter((u) => u.acount_type === "mentor");
  const mentees = users.filter((u) => u.acount_type === "mentoré");
  const nameOfMentor = (id: number | null) => (id == null ? null : users.find((u) => u.id === id)?.username ?? `#${id}`);
  const shown = useMemo(() => groups.filter((g) => !q.trim() || g.name.toLowerCase().includes(q.trim().toLowerCase())), [groups, q]);

  const run = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => {
    setBusy(true);
    try { await fn(); success(ok); after?.(); load(); } catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };

  const openManage = useCallback(async (g: Group) => {
    setManage(g); setDetail(null); setAddId(""); setMentorId(""); setMoveTo({}); setNewName(g.name);
    try { setDetail((await getGroupDetail(g.id)).data); } catch (e) { toastError(errMsg(e)); }
  }, [toastError]);

  useEffect(() => {
    if (!initialManageGroupId || loading || !groups.length) return;
    const target = groups.find((g) => g.id === initialManageGroupId);
    if (target) {
      openManage(target);
      onManagedGroupOpened?.();
    }
  }, [initialManageGroupId, loading, groups, openManage, onManagedGroupOpened]);

  const refreshManage = async () => {
    if (!manage) return;
    const fresh = (await listAllGroups()).data;
    setGroups(fresh);
    const g = fresh.find((x) => x.id === manage.id);
    if (g) { setManage(g); setDetail((await getGroupDetail(g.id)).data); } else setManage(null);
  };
  const act = (fn: () => Promise<unknown>, ok: string) => run(fn, ok, () => { refreshManage().catch(() => {}); });

  const mentoringGroups = groups.filter((g) => !g.is_community);

  return (
    <div className="stack">
      {err && <Alert>{err}</Alert>}
      <div className="admin-toolbar">
        <input data-search className="input" type="search" placeholder="Rechercher un groupe…  ( / )" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn btn-primary" onClick={() => { setCreate(true); setCName(""); setCKind("mentoring"); setCMentor(""); }}>Créer un groupe</button>
      </div>
      {loading ? <Loading variant="list" /> : shown.length === 0 ? <EmptyState icon="👥" title="Aucun groupe" /> : (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Groupe</th><th className="hide-sm">Type</th><th>Mentor</th><th>Membres</th><th /></tr></thead>
          <tbody>{shown.map((g) => (
            <tr key={g.id}>
              <td><strong>{g.name}</strong></td>
              <td className="hide-sm"><Badge tone={g.is_community ? "primary" : "neutral"}>{groupKindLabel(g)}</Badge></td>
              <td>{g.is_community ? <span className="muted">—</span> : g.mentor_id == null ? <Badge tone="danger">Sans mentor</Badge> : nameOfMentor(g.mentor_id)}</td>
              <td>{g.is_community ? <span className="muted">ouvert</span> : <Badge tone={g.is_full ? "warning" : g.n_member < 5 ? "warning" : "success"}>{g.n_member}/7</Badge>}</td>
              <td><div className="admin-actions">
                <Link className="btn btn-sm" to={`/conversations?g=${g.id}`} title="Intervenir dans la discussion">Ouvrir</Link>
                {!g.is_community && <button className="btn btn-sm" onClick={() => openManage(g)}>Gérer</button>}
                <button className="btn btn-sm btn-ghost" onClick={() => setDel(g)} aria-label={`Supprimer ${g.name}`}>Supprimer</button>
              </div></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}

      <Modal open={create} title="Créer un groupe" onClose={() => setCreate(false)} footer={<><button className="btn" onClick={() => setCreate(false)}>Annuler</button><button className="btn btn-primary" disabled={!cName.trim() || busy} onClick={() => run(() => createGroup(cName.trim(), cKind, cMentor ? Number(cMentor) : null), "Groupe créé", () => setCreate(false))}>Créer</button></>}>
        <div className="form">
          <input className="input" placeholder="Nom du groupe" maxLength={60} value={cName} onChange={(e) => setCName(e.target.value)} autoFocus />
          <select className="select" value={cKind} onChange={(e) => setCKind(e.target.value as GroupKind)}><option value="mentoring">Groupe de mentorat</option><option value="mentors">Communauté des mentors</option><option value="mentores">Communauté des bacheliers</option><option value="open">Communauté ouverte</option></select>
          {cKind === "mentoring" && <select className="select" value={cMentor} onChange={(e) => setCMentor(e.target.value)}><option value="">Sans mentor pour l'instant</option>{mentors.map((m) => <option key={m.id} value={m.id}>{m.username}</option>)}</select>}
        </div>
      </Modal>

      <ConfirmDialog open={!!del} danger busy={busy} title="Supprimer ce groupe ?" message={`« ${del?.name} » : messages et documents du groupe seront supprimés définitivement.`} confirmLabel="Supprimer" onConfirm={() => del && run(() => deleteGroup(del.id), "Groupe supprimé", () => setDel(null))} onCancel={() => setDel(null)} />

      <Modal open={!!manage} wide title={`Gérer — ${manage?.name ?? ""}`} onClose={() => setManage(null)}>
        {!detail || !manage ? <Loading variant="list" /> : (
          <div className="stack">
            <div className="row"><input className="input" value={newName} maxLength={60} onChange={(e) => setNewName(e.target.value)} aria-label="Nom" /><button className="btn" disabled={busy || !newName.trim() || newName === manage.name} onClick={() => act(() => renameGroup(manage.id, newName.trim()), "Renommé")}>Renommer</button></div>
            <section className="stack-sm">
              <h3>Mentor</h3>
              {detail.mentor ? <MemberLine u={detail.mentor} action={<button className="btn btn-sm btn-ghost" disabled={busy} onClick={() => act(() => removeUsers(manage.id, [detail.mentor!.id]), "Mentor retiré")}>Retirer</button>} /> : <span className="muted small">Aucun mentor.</span>}
              <div className="row"><select className="select" value={mentorId} onChange={(e) => setMentorId(e.target.value)}><option value="">{detail.mentor ? "Remplacer par…" : "Attribuer un mentor…"}</option>{mentors.filter((m) => m.id !== manage.mentor_id).map((m) => <option key={m.id} value={m.id}>{m.username}</option>)}</select>
                <button className="btn btn-primary" disabled={!mentorId || busy} onClick={() => act(() => addMentor(manage.id, Number(mentorId), !!detail.mentor), "Mentor attribué")}>Valider</button></div>
            </section>
            <section className="stack-sm">
              <h3>Bacheliers ({detail.members.length}/7)</h3>
              {detail.members.length === 0 && <span className="muted small">Aucun bachelier.</span>}
              {detail.members.map((m) => (
                <MemberLine key={m.id} u={m} action={<div className="admin-actions">
                  <select className="select select-auto" value={moveTo[m.id] ?? ""} onChange={(e) => setMoveTo({ ...moveTo, [m.id]: e.target.value })} aria-label={`Déplacer ${m.username}`}><option value="">Déplacer vers…</option>{mentoringGroups.filter((g) => g.id !== manage.id && !g.is_full).map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select>
                  <button className="btn btn-sm" disabled={!moveTo[m.id] || busy} onClick={() => act(() => moveUser(m.id, manage.id, Number(moveTo[m.id])), "Déplacé")}>OK</button>
                  <button className="btn btn-sm btn-ghost" disabled={busy} onClick={() => act(() => removeUsers(manage.id, [m.id]), "Retiré")}>Retirer</button></div>} />
              ))}
              <div className="row"><select className="select" value={addId} onChange={(e) => setAddId(e.target.value)}><option value="">Ajouter un bachelier…</option>{mentees.filter((u) => !detail.members.some((m) => m.id === u.id)).map((u) => <option key={u.id} value={u.id}>{u.username} ({u.filiere})</option>)}</select>
                <button className="btn btn-primary" disabled={!addId || busy || manage.is_full} onClick={() => act(() => addUsers(manage.id, [Number(addId)]), "Bachelier ajouté")}>Ajouter</button></div>
              {manage.is_full && <span className="hint">Groupe complet.</span>}
            </section>
          </div>
        )}
      </Modal>
    </div>
  );
}

function MemberLine({ u, action }: { u: PublicUser; action: React.ReactNode }) {
  return (
    <div className="member-line">
      <Link to={`/profile/${u.id}`} className="cell-user grow"><Avatar path={u.profile_path} name={u.username} size="sm" /><span><strong>{u.username}</strong><br /><span className="muted xs">{u.filiere}</span></span></Link>
      {action}
    </div>
  );
}
