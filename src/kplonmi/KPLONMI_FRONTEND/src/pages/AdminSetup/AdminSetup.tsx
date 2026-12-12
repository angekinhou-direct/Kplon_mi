import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { errMsg } from "@/api/format";
import { Alert, Badge, EmptyState, Loading } from "@/components/Ui";
import { EMPTY_ACCOUNT, EMPTY_SECRETS, createAccount, validateAccount, validateSecrets } from "../Signup/Signup.utils";
import type { AccountForm, SecretsForm } from "../Signup/Signup.types";
import type { SetupState } from "./AdminSetup.types";
import { checkSetup } from "./AdminSetup.utils";
import "./AdminSetup.css";

/** Page CACHÉE (aucun lien) : /admin/setup. Active seulement si "allowAdminSignup": true dans config.json. */
export default function AdminSetup() {
  const nav = useNavigate();
  const { signIn } = useAuth();
  const [state, setState] = useState<SetupState>("loading");
  const [a, setA] = useState<AccountForm>({ ...EMPTY_ACCOUNT, filiere: "Administration" });
  const [s, setS] = useState<SecretsForm>(EMPTY_SECRETS);
  const [adminKey, setAdminKey] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { checkSetup().then(setState); }, []);

  if (state === "loading") return <Loading variant="page" />;
  if (state !== "ready")
    return (
      <div className="container page">
        <EmptyState icon="🔒" title={state === "exists" ? "Un administrateur existe déjà" : "Page indisponible"}>
          {state === "exists" ? "Un seul compte administrateur est autorisé." : "La création du compte administrateur est désactivée."}
        </EmptyState>
      </div>
    );

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const ve = { ...validateAccount(a), ...validateSecrets(s) };
    if (Object.keys(ve).length) return setError(Object.values(ve)[0]);
    if (!adminKey) return setError("Le mot de passe administrateur (clé du serveur) est obligatoire.");
    setBusy(true);
    setError("");
    try {
      const r = await createAccount("admin", a, s, null, null, adminKey);
      if (!r.success || !r.token) return setError(r.message);
      await signIn(r.token, true);
      nav("/admin", { replace: true });
    } catch (e2) {
      setError(errMsg(e2));
    } finally {
      setBusy(false);
    }
  };

  const f = (k: keyof AccountForm) => ({ value: a[k] as string, onChange: (e: React.ChangeEvent<HTMLInputElement>) => setA({ ...a, [k]: e.target.value }) });
  const g = (k: keyof SecretsForm) => ({ value: s[k], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setS({ ...s, [k]: e.target.value }) });

  return (
    <div className="container auth-wrap">
      <form className="card narrow form" onSubmit={submit}>
        <div><Badge tone="warning">Accès restreint</Badge></div>
        <h1>Créer le compte administrateur</h1>
        {error && <Alert>{error}</Alert>}
        <input className="input" placeholder="Nom d'utilisateur" {...f("username")} />
        <div className="form-row"><input className="input" placeholder="Prénom" {...f("prenom")} /><input className="input" placeholder="Nom" {...f("nom")} /></div>
        <div className="form-row"><input className="input" type="email" placeholder="Email" {...f("email")} /><input className="input" type="tel" placeholder="Téléphone" {...f("telephone")} /></div>
        <div className="form-row"><input className="input" type="password" placeholder="Mot de passe" {...f("password")} /><input className="input" type="password" placeholder="Confirmer" {...f("password2")} /></div>
        <div className="form-row"><input className="input" type="password" placeholder="Phrase secrète n°1" {...g("secret")} /><input className="input" type="password" placeholder="Phrase secrète n°2" {...g("secret2")} /></div>
        <div className="field">
          <label htmlFor="ak">Mot de passe administrateur du serveur</label>
          <input id="ak" className="input" type="password" autoComplete="off" value={adminKey} onChange={(e) => setAdminKey(e.target.value)} />
          <span className="hint">Valeur de KPLONMI_ADMIN_SECRET_KEY dans le .env du serveur.</span>
        </div>
        <button className="btn btn-primary btn-lg" disabled={busy}>{busy ? "Création…" : "Créer l'administrateur"}</button>
      </form>
    </div>
  );
}
