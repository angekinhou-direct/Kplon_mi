import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useToast } from "@/context/ToastContext";
import { errMsg, fmtDate } from "@/api/format";
import type { Question } from "@/api/types";
import ConfirmDialog from "@/components/ConfirmDialog";
import { Alert, Badge, EmptyState, Loading } from "@/components/Ui";
import { closeQuestion, deleteQuestion, listAllQuestions } from "./Admin.utils";

export default function QuizTab() {
  const { success, error: toastError } = useToast();
  const [qs, setQs] = useState<Question[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");
  const [del, setDel] = useState<Question | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    listAllQuestions().then((r) => setQs(r.data)).catch((e) => setErr(errMsg(e))).finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const close = async (q: Question) => { try { await closeQuestion(q.id); success("Clôturé"); load(); } catch (e) { toastError(errMsg(e)); } };
  const remove = async () => { if (!del) return; try { await deleteQuestion(del.id); success("Supprimé"); setDel(null); load(); } catch (e) { toastError(errMsg(e)); setDel(null); } };

  return (
    <div className="stack">
      {err && <Alert>{err}</Alert>}
      <div className="row-between"><p className="muted mb-0">Tous les questionnaires, quel qu'en soit l'auteur.</p><Link to="/questionnaires/new" className="btn btn-primary">Nouveau</Link></div>
      {loading ? <Loading variant="list" /> : qs.length === 0 ? <EmptyState title="Aucun questionnaire" /> : (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Titre</th><th className="hide-sm">Auteur</th><th>Cible</th><th>Réponses</th><th>État</th><th /></tr></thead>
          <tbody>{qs.map((q) => (
            <tr key={q.id}><td><strong>{q.title || `#${q.id}`}</strong><br /><span className="muted xs">{fmtDate(q.created_at)}</span></td>
              <td className="hide-sm">{q.owner?.username ?? "—"}</td><td><Badge tone="primary">{q.group_id == null ? "Public" : q.group_name ?? `#${q.group_id}`}</Badge></td>
              <td>{q.n_responses ?? 0}</td><td><Badge tone={q.is_open ? "success" : "neutral"}>{q.is_open ? "Ouvert" : "Clos"}</Badge></td>
              <td><div className="admin-actions"><Link className="btn btn-sm" to="/questionnaires">Résultats</Link>{q.is_open && <button className="btn btn-sm" onClick={() => close(q)}>Clôturer</button>}<button className="btn btn-sm btn-ghost" onClick={() => setDel(q)} aria-label="Supprimer">Supprimer</button></div></td></tr>
          ))}</tbody>
        </table></div>
      )}
      <ConfirmDialog open={!!del} danger title="Supprimer ce questionnaire ?" message="Il sera supprimé avec toutes ses réponses, même s'il a été créé par un mentor." confirmLabel="Supprimer" onConfirm={remove} onCancel={() => setDel(null)} />
    </div>
  );
}
