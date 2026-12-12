import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { errMsg, fmtDate } from "@/api/format";
import type { Question, QuestionResults } from "@/api/types";
import Modal from "@/components/Modal";
import ConfirmDialog from "@/components/ConfirmDialog";
import { confetti } from "@/components/confetti";
import { Alert, Badge, EmptyState, Loading, Tabs } from "@/components/Ui";
import type { AnswerMap, QTab } from "./Questionnaires.types";
import { closeQuestion, deleteQuestion, getQuestion, getResults, listAvailable, listManaged, missingRequired, periodLabel, scopeLabel, submitResponse } from "./Questionnaires.utils";
import "./Questionnaires.css";

export default function Questionnaires() {
  const { user, isAdmin } = useAuth();
  const canManage = user?.acount_type !== "mentoré";
  const { success, error: toastError } = useToast();
  const [tab, setTab] = useState<QTab>("todo");
  const [available, setAvailable] = useState<Question[]>([]);
  const [managed, setManaged] = useState<Question[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [answering, setAnswering] = useState<Question | null>(null);
  const [values, setValues] = useState<AnswerMap>({});
  const [formErr, setFormErr] = useState("");
  const [busy, setBusy] = useState(false);

  const [results, setResults] = useState<{ q: Question; r: QuestionResults | null; msg?: string } | null>(null);
  const [confirm, setConfirm] = useState<{ q: Question; kind: "close" | "delete" } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [a, m] = await Promise.all([listAvailable(), canManage ? listManaged() : Promise.resolve(null)]);
      setAvailable(a.data);
      setManaged(m?.data ?? []);
    } catch (e) { setError(errMsg(e)); } finally { setLoading(false); }
  }, [canManage]);
  useEffect(() => { load(); }, [load]);

  const todo = useMemo(() => available.filter((q) => q.can_answer && !q.has_responded), [available]);
  const done = useMemo(() => available.filter((q) => q.can_answer && q.has_responded), [available]);

  const open = async (q: Question) => {
    try {
      const r = await getQuestion(q.id);
      setAnswering({ ...q, content: r.data.content });
      setValues({}); setFormErr("");
    } catch (e) { toastError(errMsg(e)); }
  };

  const send = async () => {
    if (!answering?.content) return;
    const items = answering.content.items;
    const miss = missingRequired(items, values);
    if (miss.length) return setFormErr(`Réponds aux questions obligatoires (${miss.length} restante${miss.length > 1 ? "s" : ""}).`);
    setBusy(true);
    try {
      const r = await submitResponse(answering.id, items, values);
      if (!r.success) return setFormErr(r.message);
      success("Merci ! Réponse enregistrée anonymement ✅");
      confetti(110);
      setAnswering(null);
      load();
    } catch (e) { setFormErr(errMsg(e)); } finally { setBusy(false); }
  };

  const showResults = async (q: Question) => {
    try { setResults({ q, r: (await getResults(q.id)).data }); }
    catch (e) { setResults({ q, r: null, msg: errMsg(e) }); }
  };

  const act = async () => {
    if (!confirm) return;
    setBusy(true);
    try {
      confirm.kind === "close" ? await closeQuestion(confirm.q.id) : await deleteQuestion(confirm.q.id);
      success(confirm.kind === "close" ? "Questionnaire clôturé" : "Questionnaire supprimé");
      setConfirm(null); load();
    } catch (e) { toastError(errMsg(e)); } finally { setBusy(false); }
  };

  const tabs = [
    { id: "todo" as QTab, label: "À répondre", count: todo.length },
    { id: "done" as QTab, label: "Déjà répondu", count: done.length },
    ...(canManage ? [{ id: "managed" as QTab, label: isAdmin ? "Tous (gestion)" : "Mes questionnaires", count: managed.length }] : []),
  ];
  const list = tab === "todo" ? todo : tab === "done" ? done : managed;

  return (
    <div className="container page stack">
      <div className="page-head">
        <div><h1>Questionnaires</h1><p className="muted mb-0">Anonymes : personne ne sait qui a répondu quoi.</p></div>
        {canManage && <Link to="/questionnaires/new" className="btn btn-primary">➕ Nouveau questionnaire</Link>}
      </div>
      {error && <Alert>{error}</Alert>}
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {loading ? <Loading variant="cards" /> : list.length === 0 ? (
        <EmptyState icon={tab === "todo" ? "🎉" : "📝"} title={tab === "todo" ? "Rien à remplir pour l'instant" : "Aucun questionnaire ici"} />
      ) : (
        <div className="grid grid-auto">
          {list.map((q) => (
            <div key={q.id} className="card card-sm q-card">
              <div className="row-between"><strong>{q.title || `Questionnaire #${q.id}`}</strong><Badge tone={q.is_open ? "success" : "neutral"}>{q.is_open ? "Ouvert" : "Clos"}</Badge></div>
              <div className="row-wrap"><Badge tone="primary">{scopeLabel(q)}</Badge>{q.period && <Badge>{periodLabel(q.period)}</Badge>}</div>
              <span className="muted xs">Par {q.owner?.username ?? "—"} · {fmtDate(q.created_at)}</span>
              {tab === "todo" && <button className="btn btn-primary" onClick={() => open(q)}>Répondre</button>}
              {tab === "done" && <span className="muted small">✅ Merci, tu as déjà répondu.</span>}
              {tab === "managed" && (
                <>
                  <div className="muted small">{q.n_responses ?? 0} réponse{(q.n_responses ?? 0) > 1 ? "s" : ""} {(q.n_responses ?? 0) < (q.min_for_results ?? 3) && `(résultats dès ${q.min_for_results ?? 3})`}</div>
                  <div className="row-wrap">
                    <button className="btn btn-sm btn-primary" onClick={() => showResults(q)}>📊 Résultats</button>
                    {q.is_open && <button className="btn btn-sm" onClick={() => setConfirm({ q, kind: "close" })}>Clôturer</button>}
                    <button className="btn btn-sm btn-ghost" onClick={() => setConfirm({ q, kind: "delete" })}>🗑️</button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      )}

      <Modal open={!!answering} wide title={answering?.title || "Questionnaire"} onClose={() => setAnswering(null)}
        footer={<><button className="btn" onClick={() => setAnswering(null)}>Annuler</button><button className="btn btn-primary" onClick={send} disabled={busy}>{busy ? "Envoi…" : "Envoyer"}</button></>}>
        {formErr && <Alert>{formErr}</Alert>}
        <p className="muted small">🕶️ Tes réponses sont anonymes. * = obligatoire.</p>
        {answering?.content?.items.map((it) => (
          <div key={it.id} className="q-item stack-sm">
            <div className="strong">{it.text}{it.required && " *"}</div>
            {it.kind === "rating" && (
              <div className="rating" role="radiogroup" aria-label={it.text}>
                {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" className={values[it.id] === n ? "is-on" : ""} onClick={() => setValues({ ...values, [it.id]: n })} aria-pressed={values[it.id] === n}>{n}</button>)}
                <span className="hint rating-hint">1 = pas du tout · 5 = tout à fait</span>
              </div>
            )}
            {it.kind === "choice" && (it.choices ?? []).map((c) => (
              <label key={c} className={`choice ${values[it.id] === c ? "is-on" : ""}`}><input type="radio" name={it.id} checked={values[it.id] === c} onChange={() => setValues({ ...values, [it.id]: c })} /> {c}</label>
            ))}
            {it.kind === "text" && <textarea className="textarea" maxLength={1000} value={(values[it.id] as string) ?? ""} onChange={(e) => setValues({ ...values, [it.id]: e.target.value })} />}
          </div>
        ))}
      </Modal>

      <Modal open={!!results} wide title={`Résultats — ${results?.q.title ?? ""}`} onClose={() => setResults(null)}>
        {results?.msg && <Alert kind="warning">{results.msg}</Alert>}
        {results?.r && (
          <div className="stack">
            <p className="muted">{results.r.n_responses} réponse(s)</p>
            {results.r.items.map((it) => (
              <div key={it.id} className="q-item stack-sm">
                <div className="strong">{it.text}</div>
                {it.kind === "rating" && <>
                  <div className="row"><span className="stat-value res-big">{it.average ?? "—"}</span><span className="muted">/ 5 · {it.n} réponse(s)</span></div>
                  {Object.entries(it.distribution ?? {}).map(([k, v]) => <div key={k} className="res-row"><span>{k} ★</span><div className="bar"><span style={{ width: `${it.n ? (v / it.n) * 100 : 0}%` }} /></div><span>{v}</span></div>)}
                </>}
                {it.kind === "choice" && Object.entries(it.counts ?? {}).map(([k, v]) => <div key={k} className="res-row res-row-choice"><span className="truncate">{k}</span><div className="bar"><span style={{ width: `${it.n ? (v / it.n) * 100 : 0}%` }} /></div><span>{v}</span></div>)}
                {it.kind === "text" && ((it.comments?.length ?? 0) ? it.comments!.map((c, i) => <div key={i} className="res-comment">{c}</div>) : <span className="muted small">Aucun commentaire.</span>)}
              </div>
            ))}
          </div>
        )}
      </Modal>

      <ConfirmDialog open={!!confirm} danger={confirm?.kind === "delete"} busy={busy} title={confirm?.kind === "delete" ? "Supprimer ce questionnaire ?" : "Clôturer ce questionnaire ?"}
        message={confirm?.kind === "delete" ? "Le questionnaire et toutes ses réponses seront supprimés." : "Plus personne ne pourra répondre. Les résultats restent consultables."}
        confirmLabel={confirm?.kind === "delete" ? "Supprimer" : "Clôturer"} onConfirm={act} onCancel={() => setConfirm(null)} />
    </div>
  );
}
