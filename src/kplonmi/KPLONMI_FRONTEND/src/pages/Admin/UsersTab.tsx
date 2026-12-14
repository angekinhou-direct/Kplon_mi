import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useToast } from "@/context/ToastContext";
import { ROLE_LABEL, errMsg, fmtDate } from "@/api/format";
import type { Group, Role, User } from "@/api/types";
import Avatar from "@/components/Avatar";
import ConfirmDialog from "@/components/ConfirmDialog";
import Modal from "@/components/Modal";
import { Alert, Badge, EmptyState, Loading } from "@/components/Ui";
import { addMentor, addUsers, deleteUser, listAllGroups, listUsers } from "./Admin.utils";
import { openConversation } from "../Conversations/Conversations.utils";

export default function UsersTab({ meId }: { meId: number }) {
  const nav = useNavigate();
  const { success, error: toastError } = useToast();
  const [users, setUsers] = useState<User[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [q, setQ] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [del, setDel] = useState<User | null>(null);
  const [place, setPlace] = useState<User | null>(null);
  const [groupId, setGroupId] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listUsers(), listAllGroups()]).then(([u, g]) => { setUsers(u.data); setGroups(g.data); }).catch((e) => setErr(errMsg(e))).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const shown = useMemo(() => {
    const s = q.trim().toLowerCase();
    return users.filter((u) => (!role || u.acount_type === role) && (!s || [u.username, u.email, u.nom, u.prenom, u.filiere, u.telephone].some((v) => (v ?? "").toLowerCase().includes(s))));
  }, [users, q, role]);

  const confirmDelete = async () => {
    if (!del) return;
    setBusy(true);
    try { await deleteUser(del.id); success(`${del.username} supprimé`); setDel(null); load(); } catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };

  const doPlace = async () => {
    if (!place || !groupId) return;
    setBusy(true);
    try {
      place.acount_type === "mentor" ? await addMentor(Number(groupId), place.id, false) : await addUsers(Number(groupId), [place.id]);
      success(`${place.username} ajouté au groupe`); setPlace(null); setGroupId(""); load();
    } catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };

  const message = async (u: User) => {
    try { const r = await openConversation(u.id); nav(`/conversations?c=${r.data.id}`); } catch (e) { toastError(errMsg(e)); }
  };

  const placeable = groups.filter((g) => !g.is_community && (place?.acount_type === "mentor" ? g.mentor_id == null : !g.is_full));

  return (
    <div className="stack">
      {err && <Alert>{err}</Alert>}
      <div className="admin-toolbar">
        <input data-search className="input" type="search" placeholder="Nom d'utilisateur, nom, email, filière…  ( / )" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="select" value={role} onChange={(e) => setRole(e.target.value as Role | "")} aria-label="Rôle"><option value="">Tous les rôles</option><option value="mentoré">Bacheliers</option><option value="mentor">Mentors</option><option value="admin">Admin</option></select>
        <button className="btn" onClick={load}>Actualiser</button>
      </div>
      <p className="muted small mb-0">{shown.length} utilisateur(s)</p>
      {loading ? <Loading variant="list" /> : shown.length === 0 ? <EmptyState title="Aucun utilisateur" /> : (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Utilisateur</th><th>Rôle</th><th className="hide-sm">Identité</th><th className="hide-sm">Contact</th><th className="hide-sm">Inscrit</th><th /></tr></thead>
          <tbody>{shown.map((u) => (
            <tr key={u.id}>
              <td><Link to={`/profile/${u.id}`} className="cell-user"><Avatar path={u.profile_path} name={u.username} size="sm" /><span><strong>{u.username}</strong><br /><span className="muted xs">{u.filiere}</span></span></Link></td>
              <td><Badge tone={u.acount_type === "admin" ? "danger" : u.acount_type === "mentor" ? "primary" : "neutral"}>{ROLE_LABEL[u.acount_type]}</Badge></td>
              <td className="hide-sm">{u.prenom} {u.nom}</td>
              <td className="hide-sm"><span className="small">{u.email}<br />{u.telephone}</span></td>
              <td className="hide-sm">{fmtDate(u.created_at)}</td>
              <td><div className="admin-actions">
                {u.id !== meId && <button className="btn btn-sm" onClick={() => message(u)}>Message</button>}
                {u.acount_type !== "admin" && <button className="btn btn-sm" onClick={() => { setPlace(u); setGroupId(""); }}>Placer</button>}
                {u.acount_type !== "admin" && <button className="btn btn-sm btn-ghost" onClick={() => setDel(u)} aria-label={`Supprimer ${u.username}`}>Supprimer</button>}
              </div></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}

      <ConfirmDialog open={!!del} danger busy={busy} title="Supprimer cet utilisateur ?" message={`« ${del?.username} » sera anonymisé et retiré de ses groupes. Ses anciens messages resteront sous « Utilisateur supprimé ».`} confirmLabel="Supprimer" onConfirm={confirmDelete} onCancel={() => setDel(null)} />
      <Modal open={!!place} title={`Placer ${place?.username ?? ""}`} onClose={() => setPlace(null)} footer={<><button className="btn" onClick={() => setPlace(null)}>Annuler</button><button className="btn btn-primary" onClick={doPlace} disabled={!groupId || busy}>Placer</button></>}>
        <p className="muted small">{place?.acount_type === "mentor" ? "Groupes sans mentor." : "Groupes de mentorat avec une place libre."}</p>
        {placeable.length === 0 ? <Alert kind="warning">Aucun groupe disponible.</Alert> : (
          <select className="select" value={groupId} onChange={(e) => setGroupId(e.target.value)}><option value="">Choisir un groupe…</option>{placeable.map((g) => <option key={g.id} value={g.id}>{g.name} ({g.n_member} membres)</option>)}</select>
        )}
      </Modal>
    </div>
  );
}
