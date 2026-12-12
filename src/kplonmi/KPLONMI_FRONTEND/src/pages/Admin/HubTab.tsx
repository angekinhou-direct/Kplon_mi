import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useToast } from "@/context/ToastContext";
import { useUsers } from "@/api/usersCache";
import { displayName, errMsg, fmtDate } from "@/api/format";
import type { Group, HubDoc } from "@/api/types";
import FileCard from "@/components/FileCard";
import { Alert, Badge, EmptyState, Loading } from "@/components/Ui";
import { deleteHubDoc, listAllGroups, listAllHub, uploadHub } from "./Admin.utils";

export default function HubTab() {
  const { success, error: toastError } = useToast();
  const [docs, setDocs] = useState<HubDoc[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [target, setTarget] = useState("public");
  const [filter, setFilter] = useState("all");
  const [busy, setBusy] = useState(false);
  const userOf = useUsers(docs.map((d) => d.sender_id));

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([listAllHub(), listAllGroups()]).then(([d, g]) => { setDocs(d.data); setGroups(g.data); }).catch((e) => setErr(errMsg(e))).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const groupName = (id: number | null) => groups.find((g) => g.id === id)?.name ?? `Groupe #${id}`;
  const shown = useMemo(() => docs.filter((d) => filter === "all" || (filter === "public" ? d.source === "public" : d.group_id === Number(filter))).sort((a, b) => b.id - a.id), [docs, filter]);

  const upload = async (files: FileList | null) => {
    const list = Array.from(files ?? []);
    if (!list.length) return;
    setBusy(true);
    try { await uploadHub(list, target === "public" ? "public" : Number(target)); success("Envoyé ✅"); load(); } catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };
  const remove = async (d: HubDoc) => { try { await deleteHubDoc(d.id); setDocs((l) => l.filter((x) => x.id !== d.id)); success("Supprimé"); } catch (e) { toastError(errMsg(e)); } };

  return (
    <div className="stack">
      {err && <Alert>{err}</Alert>}
      <div className="card card-sm stack-sm">
        <h3 className="mb-0">Envoyer un document</h3>
        <div className="admin-toolbar">
          <select className="select" value={target} onChange={(e) => setTarget(e.target.value)} aria-label="Destination"><option value="public">🌍 Hub public</option>{groups.filter((g) => !g.is_community).map((g) => <option key={g.id} value={g.id}>👥 {g.name}</option>)}</select>
          <label className="btn btn-primary" htmlFor="adm-hub">{busy ? "Envoi…" : "📎 Choisir des fichiers"}</label>
          <input id="adm-hub" className="sr-only" type="file" multiple disabled={busy} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        </div>
      </div>
      <div className="admin-toolbar"><select className="select" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filtrer"><option value="all">Tous les documents</option><option value="public">Hub public</option>{groups.filter((g) => !g.is_community).map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}</select><button className="btn" onClick={load}>↻</button></div>
      {loading ? <Loading variant="list" /> : shown.length === 0 ? <EmptyState icon="📚" title="Aucun document" /> : (
        <div className="grid grid-auto">{shown.map((d) => (
          <div key={d.id} className="card card-sm stack-sm">
            <FileCard kind={d.source === "public" ? "public_hub" : "group_hub"} name={d.path ?? ""} />
            <div className="row-wrap"><Badge tone={d.source === "public" ? "success" : "primary"}>{d.source === "public" ? "Public" : groupName(d.group_id)}</Badge><Link to={`/profile/${d.sender_id}`} className="small">{userOf(d.sender_id)?.username ?? "Utilisateur supprimé"}</Link><span className="muted xs">{fmtDate(d.created_at)}</span></div>
            <div><button className="btn btn-sm btn-ghost" aria-label={`Supprimer ${displayName(d.path)}`} onClick={() => remove(d)}>🗑️ Supprimer</button></div>
          </div>
        ))}</div>
      )}
    </div>
  );
}
