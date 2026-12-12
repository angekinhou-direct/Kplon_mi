import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { useUsers } from "@/api/usersCache";
import { errMsg, fmtDate } from "@/api/format";
import Avatar from "@/components/Avatar";
import FileCard from "@/components/FileCard";
import ConfirmDialog from "@/components/ConfirmDialog";
import { Alert, EmptyState, Loading } from "@/components/Ui";
import type { HubItem, SortKey } from "./PublicHub.types";
import { canDelete, canPublish, deleteDoc, filterSort, listPublicDocs, toItems, uploadPublicDocs } from "./PublicHub.utils";
import "./PublicHub.css";

export default function PublicHub() {
  const { user } = useAuth();
  const { success, error: toastError } = useToast();
  const [items, setItems] = useState<HubItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<SortKey>("recent");
  const [uploading, setUploading] = useState(false);
  const [over, setOver] = useState(false);
  const [toDelete, setToDelete] = useState<HubItem | null>(null);

  const userOf = useUsers(items.map((d) => d.sender_id));
  const nameOf = (id: number) => userOf(id)?.username ?? "";

  const load = useCallback(() => {
    setLoading(true);
    listPublicDocs().then((r) => setItems(toItems(r.data))).catch((e) => setError(errMsg(e))).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const shown = useMemo(() => filterSort(items, q, sort, null, nameOf), [items, q, sort, userOf]); // eslint-disable-line

  const upload = async (files: FileList | File[] | null) => {
    const list = Array.from(files ?? []);
    if (!list.length) return;
    setUploading(true);
    try {
      const r = await uploadPublicDocs(list);
      r.success ? success(`${list.length} document(s) publié(s) ✅`) : toastError("Certains fichiers n'ont pas pu être envoyés.");
      load();
    } catch (e) { toastError(errMsg(e)); } finally { setUploading(false); }
  };

  const remove = async () => {
    if (!toDelete) return;
    try { await deleteDoc(toDelete.id); setItems((l) => l.filter((d) => d.id !== toDelete.id)); success("Document supprimé"); }
    catch (e) { toastError(errMsg(e)); } finally { setToDelete(null); }
  };

  return (
    <div className="container page stack">
      <div className="page-head"><div><h1>Hub public</h1><p className="muted mb-0">Ressources ouvertes à tous les membres : tout le monde peut y publier.</p></div></div>
      {error && <Alert>{error}</Alert>}

      {canPublish(user) ? (
        <div className={`drop ${over ? "is-over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files); }}>
          <p className="mb-2">Glisse des fichiers ici ou</p>
          <label className="btn btn-primary" htmlFor="hub-up">{uploading ? "Envoi…" : "📎 Publier des documents"}</label>
          <input id="hub-up" className="sr-only" type="file" multiple disabled={uploading} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
        </div>
            ) : null}

      <div className="hub-toolbar">
        <input data-search className="input" type="search" placeholder="Rechercher un document ou un auteur…  ( / )" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="select" value={sort} onChange={(e) => setSort(e.target.value as SortKey)} aria-label="Trier"><option value="recent">Plus récents</option><option value="old">Plus anciens</option><option value="name">Nom (A–Z)</option></select>
        <button className="btn" onClick={load}>↻ Actualiser</button>
      </div>

      {loading ? <Loading variant="cards" /> : shown.length === 0 ? (
        <EmptyState icon="📚" title={items.length ? "Aucun résultat" : "Aucun document pour l'instant"}>{items.length ? "Essaie un autre mot-clé." : "Les premières ressources apparaîtront ici."}</EmptyState>
      ) : (
        <div className="grid grid-auto">
          {shown.map((d) => (
            <div key={d.id} className="card card-sm hub-doc">
              <FileCard kind="public_hub" name={d.path ?? ""} />
              <div className="row-between">
                <Link to={`/profile/${d.sender_id}`} className="row small"><Avatar path={userOf(d.sender_id)?.profile_path} name={nameOf(d.sender_id) || "?"} size="xs" /><span className="truncate">{nameOf(d.sender_id) || "Utilisateur supprimé"}</span></Link>
                <span className="muted xs">{fmtDate(d.created_at)}</span>
              </div>
              {canDelete(user, d) && <button className="btn btn-sm btn-ghost" onClick={() => setToDelete(d)}>🗑️ Supprimer</button>}
            </div>
          ))}
        </div>
      )}
      <ConfirmDialog open={!!toDelete} danger title="Supprimer ce document ?" message={`« ${toDelete?.name} » sera supprimé pour tout le monde.`} confirmLabel="Supprimer" onConfirm={remove} onCancel={() => setToDelete(null)} />
    </div>
  );
}
