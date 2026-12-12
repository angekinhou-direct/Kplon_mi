import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { errMsg } from "@/api/format";
import { Alert, Loading } from "@/components/Ui";
import type { DraftItem, Target } from "./QuestionnaireCreate.types";
import { createQuestionnaire, currentPeriod, listMyGroups, monthlyTemplate, newItem, targetsFor, validateDraft } from "./QuestionnaireCreate.utils";
import "./QuestionnaireCreate.css";

const KIND_LABEL = { rating: "Note de 1 à 5", choice: "Choix unique", text: "Texte libre" } as const;

export default function QuestionnaireCreate() {
  const { user } = useAuth();
  const nav = useNavigate();
  const { success } = useToast();
  const [targets, setTargets] = useState<Target[] | null>(null);
  const [target, setTarget] = useState("");
  const [title, setTitle] = useState("");
  const [period, setPeriod] = useState(currentPeriod());
  const [items, setItems] = useState<DraftItem[]>([newItem("rating")]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!user) return;
    listMyGroups().then((r) => {
      const t = targetsFor(user, r.data);
      setTargets(t);
      if (t.length) setTarget(t[0].value);
    }).catch((e) => { setError(errMsg(e)); setTargets([]); });
  }, [user]);

  const patch = (uid: number, p: Partial<DraftItem>) => setItems((l) => l.map((i) => (i.uid === uid ? { ...i, ...p } : i)));
  const move = (idx: number, d: -1 | 1) => setItems((l) => { const a = [...l]; const j = idx + d; if (j < 0 || j >= a.length) return a; [a[idx], a[j]] = [a[j], a[idx]]; return a; });

  const submit = async () => {
    const v = validateDraft(title, items);
    if (v) return setError(v);
    if (!target) return setError("Choisis la destination du questionnaire.");
    setBusy(true); setError("");
    try {
      const r = await createQuestionnaire(title, items, target, period);
      if (!r.success) return setError(r.message);
      success("Questionnaire créé ✅");
      nav("/questionnaires");
    } catch (e) { setError(errMsg(e)); } finally { setBusy(false); }
  };

  if (!targets) return <Loading variant="page" />;

  return (
    <div className="container page narrow-lg stack">
      <div className="page-head"><h1>Nouveau questionnaire</h1><Link to="/questionnaires" className="btn">Annuler</Link></div>
      {error && <Alert>{error}</Alert>}
      {targets.length === 0 ? (
        <Alert kind="warning">Tu n'as aucun groupe à qui envoyer un questionnaire. Un mentor doit d'abord animer un groupe.</Alert>
      ) : (
        <>
          <div className="card form">
            <div className="field"><label htmlFor="t">Titre</label><input id="t" className="input" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Ex. Satisfaction de novembre" /></div>
            <div className="form-row">
              <div className="field"><label htmlFor="d">Destination</label><select id="d" className="select" value={target} onChange={(e) => setTarget(e.target.value)}>{targets.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}</select>
                <span className="hint">{target === "public" ? "Tous les membres pourront répondre." : "Les bacheliers de ce groupe pourront répondre."}</span></div>
              <div className="field"><label htmlFor="p">Période</label><input id="p" className="input" type="month" value={period} onChange={(e) => setPeriod(e.target.value)} /></div>
            </div>
            <div><button type="button" className="btn btn-sm btn-soft" onClick={() => setItems(monthlyTemplate())}>✨ Utiliser le modèle « satisfaction mensuelle »</button></div>
          </div>

          {items.map((it, idx) => (
            <div key={it.uid} className="card qb-item">
              <div className="qb-head">
                <span className="qb-num">{idx + 1}</span>
                <select className="select select-auto" value={it.kind} onChange={(e) => patch(it.uid, { kind: e.target.value as DraftItem["kind"] })} aria-label="Type de question">{Object.entries(KIND_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
                <div className="qb-actions">
                  <button className="btn btn-icon btn-ghost btn-sm" onClick={() => move(idx, -1)} disabled={idx === 0} aria-label="Monter">↑</button>
                  <button className="btn btn-icon btn-ghost btn-sm" onClick={() => move(idx, 1)} disabled={idx === items.length - 1} aria-label="Descendre">↓</button>
                  <button className="btn btn-icon btn-ghost btn-sm" onClick={() => setItems((l) => l.filter((x) => x.uid !== it.uid))} aria-label="Supprimer">🗑️</button>
                </div>
              </div>
              <input className="input" maxLength={500} placeholder="Intitulé de la question" value={it.text} onChange={(e) => patch(it.uid, { text: e.target.value })} />
              {it.kind === "choice" && <div className="field"><textarea className="textarea" placeholder={"Une proposition par ligne\nOui\nNon"} value={it.choicesText} onChange={(e) => patch(it.uid, { choicesText: e.target.value })} /><span className="hint">Au moins 2 propositions.</span></div>}
              <label className="check"><input type="checkbox" checked={it.required} onChange={(e) => patch(it.uid, { required: e.target.checked })} /> Réponse obligatoire</label>
            </div>
          ))}
          <div className="row-between">
            <button className="btn" onClick={() => items.length < 50 && setItems([...items, newItem("rating")])}>➕ Ajouter une question</button>
            <button className="btn btn-primary btn-lg" onClick={submit} disabled={busy}>{busy ? "Création…" : "Publier le questionnaire"}</button>
          </div>
        </>
      )}
    </div>
  );
}
