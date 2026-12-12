import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errMsg, fmtDate } from "@/api/format";
import type { HubDoc, Message, User } from "@/api/types";
import { useUsers } from "@/api/usersCache";
import { useToast } from "@/context/ToastContext";
import Avatar from "@/components/Avatar";
import FileCard from "@/components/FileCard";
import { Alert, EmptyState, Loading } from "@/components/Ui";
import type { Selection } from "./Conversations.types";
import { deleteHubDoc, listFileMessages, listGroupHub, uploadGroupHub } from "./Conversations.utils";

/**
 * Onglet « Hub » (groupe ou communauté) / « Fichiers » (conversation privée).
 *  - groupe : les documents du hub + les fichiers envoyés dans la discussion ;
 *  - conversation privée : les fichiers échangés dans la discussion.
 */
export default function HubPane({ sel, me }: { sel: Selection; me: User }) {
  const isGroup = sel.kind === "group";
  const { success, error: toastError } = useToast();
  const [docs, setDocs] = useState<HubDoc[]>([]);
  const [files, setFiles] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const userOf = useUsers([...docs.map((d) => d.sender_id), ...files.map((m) => m.sender_id)]);

  const load = useCallback(() => {
    setLoading(true); setErr("");
    Promise.all([isGroup ? listGroupHub(sel.id).then((r) => r.data) : Promise.resolve([] as HubDoc[]), listFileMessages(sel)])
      .then(([d, f]) => { setDocs(d); setFiles(f); })
      .catch((e) => setErr(errMsg(e)))
      .finally(() => setLoading(false));
  }, [sel.kind, sel.id, isGroup]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(load, [load]);

  const upload = async (list: FileList | null) => {
    const arr = Array.from(list ?? []);
    if (!arr.length) return;
    setBusy(true);
    try { await uploadGroupHub(sel.id, arr); success("Document(s) ajouté(s) au hub ✅"); load(); }
    catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };
  const remove = async (d: HubDoc) => {
    try { await deleteHubDoc(d.id); setDocs((l) => l.filter((x) => x.id !== d.id)); } catch (e) { toastError(errMsg(e)); }
  };

  const author = (id: number | null) => (
    <Link to={`/profile/${id}`} className="row small">
      <Avatar path={userOf(id)?.profile_path} name={userOf(id)?.username ?? "?"} size="xs" />{userOf(id)?.username ?? "Utilisateur supprimé"}
    </Link>
  );

  return (
    <div className="hub-pane">
      {err && <Alert>{err}</Alert>}
      {loading ? <Loading variant="list" /> : (
        <>
          {isGroup && (
            <section className="stack-sm">
              <div className="row-between">
                <h3 className="mb-0">📚 Documents du hub</h3>
                <label className="btn btn-primary btn-sm" htmlFor="grp-hub-up">{busy ? "Envoi…" : "📎 Ajouter un document"}</label>
                <input id="grp-hub-up" className="sr-only" type="file" multiple disabled={busy} onChange={(e) => { upload(e.target.files); e.target.value = ""; }} />
              </div>
              {docs.length === 0 ? <EmptyState icon="📚" title="Le hub est vide">Partage des fiches, anciens cours ou sujets avec le groupe.</EmptyState> : docs.map((d) => (
                <div key={d.id} className="card card-sm stack-sm">
                  <FileCard kind="group_hub" name={d.path ?? ""} />
                  <div className="row-between">{author(d.sender_id)}<span className="muted xs">{fmtDate(d.created_at)}</span></div>
                  {(me.acount_type === "admin" || me.id === d.sender_id) && <div><button className="btn btn-sm btn-ghost" onClick={() => remove(d)}>🗑️ Supprimer</button></div>}
                </div>
              ))}
            </section>
          )}
          <section className="stack-sm">
            <h3 className="mb-0">💬 Fichiers de la discussion</h3>
            {files.length === 0 ? <EmptyState icon="📎" title="Aucun fichier échangé">Les fichiers envoyés avec le trombone 📎 apparaissent ici.</EmptyState> : files.map((m) => (
              <div key={m.id} className="card card-sm stack-sm">
                <FileCard kind="conv_group_doc" name={m.path ?? ""} />
                <div className="row-between">{author(m.sender_id)}<span className="muted xs">{fmtDate(m.created_at)}</span></div>
              </div>
            ))}
          </section>
        </>
      )}
    </div>
  );
}
