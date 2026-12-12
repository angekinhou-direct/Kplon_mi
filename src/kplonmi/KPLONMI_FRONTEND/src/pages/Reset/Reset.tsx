import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useToast } from "@/context/ToastContext";
import { errMsg } from "@/api/format";
import { Alert, Tabs } from "@/components/Ui";
import type { ResetForm, ResetTab } from "./Reset.types";
import { EMPTY, passwordProblem, runQuestion, runReset } from "./Reset.utils";
import "./Reset.css";

/** Page publique /reset : mot de passe oublié, changer une phrase secrète, retrouver une question secrète. */
export default function Reset() {
  const nav = useNavigate();
  const { success } = useToast();
  const [tab, setTab] = useState<ResetTab>("password");
  const [f, setF] = useState<ResetForm>(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [question, setQuestion] = useState<string | null | undefined>(undefined);

  const set = (k: keyof ResetForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: k === "which" ? Number(e.target.value) : e.target.value } as ResetForm);
  const switchTab = (t: ResetTab) => { setTab(t); setError(""); setQuestion(undefined); };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(""); setQuestion(undefined);
    if (tab === "password") {
      const p = passwordProblem(f);
      if (p) return setError(p);
    }
    setBusy(true);
    try {
      if (tab === "question") {
        const r = await runQuestion(f);
        if (!r.success) return setError(r.message);
        setQuestion(r.data ?? null);
        return;
      }
      const r = await runReset(tab, f);
      if (!r.success) return setError(r.message);
      success(tab === "password" ? "Mot de passe modifié. Connecte-toi avec le nouveau." : "Phrase secrète modifiée ✅");
      if (tab === "password") nav("/login");
      else setF(EMPTY);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  const idFields = (
    <>
      <input className="input" placeholder="Nom d'utilisateur" required value={f.username} onChange={set("username")} autoComplete="username" />
      <input className="input" placeholder="Email ou téléphone (celui de l'inscription)" required value={f.identifier} onChange={set("identifier")} />
    </>
  );
  const which = (
    <select className="select" value={f.which} onChange={set("which")} aria-label="Quelle phrase secrète">
      <option value={1}>Phrase secrète n°1</option>
      <option value={2}>Phrase secrète n°2</option>
    </select>
  );

  return (
    <div className="container auth-wrap">
      <div className="card reset-card stack">
        <h1>Récupérer mon compte</h1>
        <Tabs value={tab} onChange={switchTab} tabs={[
          { id: "password", label: "Mot de passe oublié" },
          { id: "secret", label: "Changer une phrase" },
          { id: "question", label: "Retrouver une question" },
        ]} />
        <form className="form" onSubmit={submit}>
          {error && <Alert>{error}</Alert>}

          {tab === "password" && (<>
            <p className="muted small mb-0">Prouve que c'est bien toi avec tes <strong>deux phrases secrètes</strong>.</p>
            {idFields}
            <input className="input" type="password" placeholder="Phrase secrète n°1" required value={f.secret1} onChange={set("secret1")} autoComplete="off" />
            <input className="input" type="password" placeholder="Phrase secrète n°2" required value={f.secret2} onChange={set("secret2")} autoComplete="off" />
            <input className="input" type="password" placeholder="Nouveau mot de passe" required value={f.newPassword} onChange={set("newPassword")} autoComplete="new-password" />
            <input className="input" type="password" placeholder="Confirmer le nouveau mot de passe" required value={f.confirm} onChange={set("confirm")} autoComplete="new-password" />
          </>)}

          {tab === "secret" && (<>
            <p className="muted small mb-0">Il faut ton <strong>mot de passe</strong> et <strong>l'autre</strong> phrase secrète (pas celle que tu changes).</p>
            {idFields}{which}
            <input className="input" type="password" placeholder="Mot de passe" required value={f.password} onChange={set("password")} autoComplete="current-password" />
            <input className="input" type="password" placeholder={`Phrase secrète n°${f.which === 1 ? 2 : 1} actuelle`} required value={f.other} onChange={set("other")} autoComplete="off" />
            <input className="input" type="password" placeholder="Nouvelle phrase secrète" required value={f.newSecret} onChange={set("newSecret")} autoComplete="off" />
          </>)}

          {tab === "question" && (<>
            <p className="muted small mb-0">Donne ton <strong>mot de passe</strong> et la <strong>phrase secrète</strong> dont tu veux revoir la question (l'indice).</p>
            {idFields}{which}
            <input className="input" type="password" placeholder="Mot de passe" required value={f.password} onChange={set("password")} autoComplete="current-password" />
            <input className="input" type="password" placeholder={`Phrase secrète n°${f.which}`} required value={f.secret} onChange={set("secret")} autoComplete="off" />
            {question !== undefined && (
              <div className="reset-question" role="status">
                <div className="muted xs">Question de la phrase n°{f.which}</div>
                <strong>{question || "Aucune question n'a été définie pour cette phrase."}</strong>
              </div>
            )}
          </>)}

          <button className="btn btn-primary btn-lg" disabled={busy}>{busy ? "…" : tab === "question" ? "Afficher la question" : tab === "password" ? "Changer mon mot de passe" : "Changer la phrase"}</button>
        </form>
        <p className="center mb-0"><Link to="/login">← Retour à la connexion</Link></p>
      </div>
    </div>
  );
}
