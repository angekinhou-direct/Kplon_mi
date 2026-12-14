import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useHotkeys } from "@/hooks/useHotkeys";
import { errMsg } from "@/api/format";
import BrandLogo from "@/components/BrandLogo";
import Icon from "@/components/Icons";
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
      <form className="card auth-card form" onSubmit={submit} noValidate>
        <div className="auth-head">
          <div className="auth-logo-box">
            <BrandLogo size={56} />
          </div>
          <div className="auth-campus-pill">
            <span className="auth-campus-dot" aria-hidden="true" />
            <span>Réseau Universitaire Béninois • UAC · UNA · UP · UNSTIM</span>
          </div>
          <h1>Bon retour parmi nous !</h1>
          <p className="auth-sub">Accède à ton groupe de mentorat, tes ressources et tes discussions.</p>
        </div>

        {error && <Alert>{error}</Alert>}

        <div className="field">
          <label htmlFor="username">Nom d'utilisateur</label>
          <input id="username" className="input" autoComplete="username" autoFocus required placeholder="Ex: koffi_uac" value={f.username} onChange={set("username")} />
        </div>
        <div className="field">
          <div className="row-between">
            <label htmlFor="identifier">Identifiant / Contact Bénin</label>
            <span className="xs muted">Email ou téléphone</span>
          </div>
          <input id="identifier" className="input" autoComplete="email" required placeholder="+229 97 00 00 00 ou prenom.nom@uac.bj" value={f.identifier} onChange={set("identifier")} />
        </div>
        <div className="field">
          <div className="row-between">
            <label htmlFor="password">Mot de passe</label>
            <Link to="/reset" className="xs auth-forgot">Mot de passe oublié ?</Link>
          </div>
          <div className="pwd-wrap">
            <input id="password" className="input grow" type={showPwd ? "text" : "password"} autoComplete="current-password" required placeholder="••••••••••••" value={f.password} onChange={set("password")} />
            <button type="button" className="btn btn-ghost btn-icon pwd-toggle" onClick={() => setShowPwd((v) => !v)} aria-label={showPwd ? "Masquer" : "Afficher"}>
              <Icon name={showPwd ? "eyeOff" : "eye"} size={19} />
            </button>
          </div>
        </div>

        {showAdmin && (
          <div className="field admin-field">
            <label htmlFor="admin">Mot de passe administrateur</label>
            <input id="admin" className="input" type="password" autoComplete="off" value={f.adminPassword} onChange={set("adminPassword")} />
            <span className="hint">Réservé au compte administrateur.</span>
          </div>
        )}

        <div className="row-between auth-options">
          <label className="check">
            <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} /> Se souvenir de moi
          </label>
          <span className="auth-secure-pill">
            <Icon name="shield" size={14} />
            <span>Connexion sécurisée</span>
          </span>
        </div>

        <button className="btn btn-primary btn-lg btn-block" disabled={busy}>
          {busy ? "Connexion…" : "Se connecter à mon espace"}
        </button>

        <div className="auth-links">
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowAdmin((v) => !v)}>
            {showAdmin ? "Masquer" : "Accès"} administrateur
          </button>
        </div>

        <hr className="divider" />
        <div className="auth-footer">
          <p className="muted small mb-0">Pas encore de compte ?</p>
          <Link to="/signup" className="auth-signup-link">
            <span>Rejoins un groupe de mentorat (S'inscrire)</span>
            <Icon name="arrowRight" size={16} />
          </Link>
        </div>
      </form>
      <p className="auth-micro-note">KPLON MI • Solidarité Universitaire Béninoise • Porto-Novo · Abomey-Calavi · Parakou</p>
    </div>
  );
}
