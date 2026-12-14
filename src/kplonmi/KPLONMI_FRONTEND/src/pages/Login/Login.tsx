import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useHotkeys } from "@/hooks/useHotkeys";
import { errMsg } from "@/api/format";
import { Alert } from "@/components/Ui";
import { login, needsAdminPassword } from "./Login.utils";
import "./Login.css";

export default function Login() {
  const { user, signIn } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const from = (loc.state as { from?: string } | null)?.from ?? "/";

  const [f, setF] = useState({ username: "", identifier: "", password: "", adminPassword: "" });
  const [remember, setRemember] = useState(true);
  const [showAdmin, setShowAdmin] = useState(new URLSearchParams(loc.search).has("admin"));
  const [showPwd, setShowPwd] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");


  useHotkeys({ "ctrl+shift+a": () => setShowAdmin((v) => !v) });

  if (user) return <Navigate to={from} replace />;

  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await login(f);
      if (!res.success || !res.token) {
        if (needsAdminPassword(res.message) && !showAdmin) {
          setShowAdmin(true);
          setError("Ce compte demande le mot de passe administrateur : renseignez-le ci-dessous.");
        } else setError(res.message || "Connexion impossible.");
        return;
      }
      await signIn(res.token, remember);
      nav(from, { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="container auth-wrap">
      <form className="auth-card form" onSubmit={submit} noValidate>
        <img className="auth-logo logo-light" src="/logo-lockup.png" width={820} height={232} alt="KPLON MI : guider, apprendre, réussir" />
        <img className="auth-logo logo-dark" src="/logo-lockup-dark.png" width={820} height={232} alt="" aria-hidden="true" />
        <h1>Connexion</h1>
        <p className="auth-sub">Retrouve ton groupe de mentorat.</p>
        {error && <Alert>{error}</Alert>}
        <div className="field">
          <label htmlFor="username">Nom d'utilisateur</label>
          <input id="username" className="input" autoComplete="username" autoFocus required value={f.username} onChange={set("username")} />
        </div>
        <div className="field">
          <label htmlFor="identifier">Email ou téléphone</label>
          <input id="identifier" className="input" autoComplete="email" required value={f.identifier} onChange={set("identifier")} />
          <span className="hint">Celui utilisé à l'inscription.</span>
        </div>
        <div className="field">
          <label htmlFor="password">Mot de passe</label>
          <div className="row">
            <input id="password" className="input grow" type={showPwd ? "text" : "password"} autoComplete="current-password" required value={f.password} onChange={set("password")} />
            <button type="button" className="btn" onClick={() => setShowPwd((v) => !v)} aria-pressed={showPwd}>{showPwd ? "Masquer" : "Afficher"}</button>
          </div>
        </div>
        {showAdmin && (
          <div className="field admin-field">
            <label htmlFor="admin">Mot de passe administrateur</label>
            <input id="admin" className="input" type="password" autoComplete="off" value={f.adminPassword} onChange={set("adminPassword")} />
            <span className="hint">Réservé au compte administrateur.</span>
          </div>
        )}
        <label className="check">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Rester connecté sur cet appareil
        </label>
        <button className="btn btn-primary btn-lg btn-block" disabled={busy}>{busy ? "Connexion…" : "Se connecter"}</button>
        <div className="auth-links">
          <Link to="/reset" className="btn btn-ghost btn-sm">Mot de passe oublié ?</Link>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowAdmin((v) => !v)}>{showAdmin ? "Masquer" : "Accès"} administrateur</button>
        </div>
        <hr className="divider" />
        <p className="center mb-0">Pas encore de compte ? <Link to="/signup">S'inscrire</Link></p>
      </form>

    </div>
  );
}
