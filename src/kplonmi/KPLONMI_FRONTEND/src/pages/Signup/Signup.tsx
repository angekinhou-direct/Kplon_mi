import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { errMsg } from "@/api/format";
import BrandLogo from "@/components/BrandLogo";
import Icon from "@/components/Icons";
import { Alert, Spinner } from "@/components/Ui";
import { confetti } from "@/components/confetti";
import type { SignupOptions } from "@/api/types";
import PlacementPicker from "./PlacementPicker";
import type { AccountForm, Placement, SecretsForm, SignupRole } from "./Signup.types";
import { EMPTY_ACCOUNT, EMPTY_SECRETS, PLAN_LABEL, createAccount, getSignupOptions, uploadProfile, validateAccount, validateSecrets } from "./Signup.utils";
import "./Signup.css";

const STEPS = ["Rôle", "Compte", "Groupe", "Sécurité"];

export default function Signup() {
  const { user, signIn } = useAuth();
  const nav = useNavigate();
  const [params] = useSearchParams();
  const initialRole: SignupRole = params.get("role") === "mentor" ? "mentor" : "mentoré";

  const [step, setStep] = useState(0);
  const [role, setRole] = useState<SignupRole>(initialRole);
  const [acc, setAcc] = useState<AccountForm>(EMPTY_ACCOUNT);
  const [sec, setSec] = useState<SecretsForm>(EMPTY_SECRETS);
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [placement, setPlacement] = useState<Placement>(null);
  const [options, setOptions] = useState<SignupOptions | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadOptions = () => getSignupOptions().then((r) => setOptions(r.data)).catch((e) => setError(errMsg(e)));
  useEffect(() => {
    loadOptions();
  }, []);
  useEffect(() => {
    if (!photo) return setPreview(null);
    const u = URL.createObjectURL(photo);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [photo]);

  if (user) return <Navigate to="/" replace />;

  const setA = (k: keyof AccountForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setAcc({ ...acc, [k]: e.target.value });
  const setS = (k: keyof SecretsForm) => (e: React.ChangeEvent<HTMLInputElement>) => setSec({ ...sec, [k]: e.target.value });
  const err = (k: string) => (errors[k] ? <span className="hint text-danger">{errors[k]}</span> : null);

  const next = () => {
    setError("");
    if (step === 1) {
      const e = validateAccount(acc);
      setErrors(e);
      if (Object.keys(e).length) return;
    }
    if (step === 2) {
      const none = !options || (options.groups_without_mentor.length === 0 && (role === "mentor" || options.mentors.length === 0));
      if (!placement) return setError(none ? "Donne un nom à ton groupe." : "Choisis un groupe pour continuer.");
      if (placement.kind === "new" && !placement.name.trim()) return setError("Donne un nom à ton groupe.");
    }
    setStep(step + 1);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const ve = validateSecrets(sec);
    setErrors(ve);
    if (Object.keys(ve).length) return;
    setBusy(true);
    setError("");
    try {
      const path = photo ? await uploadProfile(photo) : null;
      const res = await createAccount(role, acc, sec, placement, path);
      if (!res.success || !res.token) {
        if (res.code === "GroupsAvailable") {
          await loadOptions();
          setPlacement(null);
          setStep(2);
          setError("Des groupes sont disponibles : choisis-en un.");
        } else setError(res.message || "Création impossible.");
        return;
      }
      await signIn(res.token, true);
      confetti();
      nav("/conversations", { replace: true });
    } catch (e2) {
      setError(errMsg(e2));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="container auth-wrap">
      <div className="card narrow-lg signup-card">
        <div className="signup-head">
          <div className="signup-badge">
            <Icon name="school" size={16} />
            <span>Rentrée Universitaire • Bénin</span>
          </div>
          <div className="row" style={{ justifyContent: "center" }}>
            <BrandLogo size={38} />
            <h1 className="mb-0">Rejoins la communauté <span className="signup-accent">Kplɔnmi</span></h1>
          </div>
          <p className="muted small mb-0">
            L'orientation et le parrainage académique bienveillant pour sécuriser ton parcours de la L1 jusqu'au diplôme.
          </p>
        </div>

        <div className="steps" aria-hidden="true">{STEPS.map((_, i) => <span key={i} className={`step ${i <= step ? "is-done" : ""}`} />)}</div>
        <div className="step-label">Étape {step + 1} sur {STEPS.length} — {STEPS[step]}</div>
        {error && <div className="mb-4"><Alert>{error}</Alert></div>}

        {step === 0 && (
          <div className="grid grid-2">
            {([
              ["mentoré", "school", "Nouveau Bachelier", "Je rejoins un groupe de 5 à 7 bacheliers avec un mentor de ma filière."] as const,
              ["mentor", "shield", "Devenir Mentor L2/L3", "J'ai validé ma première année et j'accompagne un groupe."] as const,
            ]).map(([r, iconName, t, d]) => (
              <button key={r} type="button" className={`role-card ${role === r ? "is-selected" : ""}`} onClick={() => { setRole(r); setPlacement(null); }}>
                <span className="role-icon"><Icon name={iconName} size={26} /></span>
                <strong>{t}</strong>
                <span className="muted small">{d}</span>
              </button>
            ))}
          </div>
        )}

        {step === 1 && (
          <div className="form">
            <div className="photo-pick">
              {preview ? <img className="photo-preview" src={preview} alt="Aperçu" /> : <div className="photo-preview" />}
              <div className="stack-sm">
                <label className="btn btn-sm" htmlFor="photo">Choisir une photo (facultatif)</label>
                <input id="photo" className="sr-only" type="file" accept="image/*" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} />
                <span className="hint">Visible par les autres membres, avec ton nom d'utilisateur.</span>
              </div>
            </div>
            <div className="field">
              <label htmlFor="username">Nom d'utilisateur (public)</label>
              <input id="username" className="input" value={acc.username} onChange={setA("username")} autoComplete="username" placeholder="Ex: koffi_ifri" />
              <span className="hint">C'est ce que les autres verront : pas ton vrai nom.</span>{err("username")}
            </div>
            <div className="form-row">
              <div className="field"><label htmlFor="prenom">Prénom (privé)</label><input id="prenom" className="input" value={acc.prenom} onChange={setA("prenom")} autoComplete="given-name" placeholder="Ex: Koffi" />{err("prenom")}</div>
              <div className="field"><label htmlFor="nom">Nom (privé)</label><input id="nom" className="input" value={acc.nom} onChange={setA("nom")} autoComplete="family-name" placeholder="Ex: MENSAH" />{err("nom")}</div>
            </div>
            <div className="form-row">
              <div className="field"><label htmlFor="email">Adresse Email</label><input id="email" className="input" type="email" value={acc.email} onChange={setA("email")} autoComplete="email" placeholder="koffi.mensah@uac.bj" />{err("email")}</div>
              <div className="field"><label htmlFor="tel">WhatsApp / Téléphone Bénin</label><input id="tel" className="input" type="tel" value={acc.telephone} onChange={setA("telephone")} autoComplete="tel" placeholder="+229 97 00 00 00" />{err("telephone")}</div>
            </div>
            <div className="form-row">
              <div className="field"><label htmlFor="filiere">Filière d'affectation</label><input id="filiere" className="input" value={acc.filiere} onChange={setA("filiere")} placeholder="Ex: Génie logiciel (IFRI - UAC)" />{err("filiere")}</div>
              {role === "mentoré" && (
                <div className="field"><label htmlFor="plan">Formule souhaitée</label>
                  <select id="plan" className="select" value={acc.plan} onChange={setA("plan")}>{Object.entries(PLAN_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
                </div>
              )}
            </div>
            <div className="form-row">
              <div className="field"><label htmlFor="pwd">Mot de passe</label><input id="pwd" className="input" type="password" value={acc.password} onChange={setA("password")} autoComplete="new-password" />{err("password")}</div>
              <div className="field"><label htmlFor="pwd2">Confirmer</label><input id="pwd2" className="input" type="password" value={acc.password2} onChange={setA("password2")} autoComplete="new-password" />{err("password2")}</div>
            </div>
          </div>
        )}

        {step === 2 && (!options ? <Spinner label="Recherche des groupes disponibles…" /> : (
          <PlacementPicker role={role} options={options} filiere={acc.filiere} value={placement} nameMax={60} onChange={setPlacement} />
        ))}

        {step === 3 && (
          <form id="final" className="form" onSubmit={submit}>
            <Alert kind="info">Ces deux phrases secrètes te permettront de récupérer ton compte si tu oublies ton mot de passe. Note-les bien.</Alert>
            <div className="field"><label htmlFor="s1">Phrase secrète n°1</label><input id="s1" className="input" type="password" value={sec.secret} onChange={setS("secret")} />{err("secret")}</div>
            <div className="field"><label htmlFor="q1">Indice pour t'en souvenir (facultatif)</label><input id="q1" className="input" value={sec.secretQuestion} onChange={setS("secretQuestion")} /></div>
            <div className="field"><label htmlFor="s2">Phrase secrète n°2</label><input id="s2" className="input" type="password" value={sec.secret2} onChange={setS("secret2")} />{err("secret2")}</div>
            <div className="field"><label htmlFor="q2">Indice (facultatif)</label><input id="q2" className="input" value={sec.secretQuestion2} onChange={setS("secretQuestion2")} /></div>
          </form>
        )}

        <div className="nav-buttons">
          {step > 0 ? <button type="button" className="btn" onClick={() => { setError(""); setStep(step - 1); }}>Retour</button> : <Link to="/login" className="btn btn-ghost">Déjà un compte ? Se connecter</Link>}
          {step < STEPS.length - 1 ? (
            <button type="button" className="btn btn-primary" onClick={next}>
              <span>Continuer</span>
              <Icon name="arrowRight" size={16} />
            </button>
          ) : (
            <button className="btn btn-primary" form="final" disabled={busy}>
              <span>{busy ? "Création…" : "Créer mon compte Kplɔnmi"}</span>
            </button>
          )}
        </div>

        <div className="signup-privacy">
          <Icon name="shield" size={16} />
          <span>Données hébergées en conformité APDP Bénin. Aucun partage tiers.</span>
        </div>
      </div>
    </div>
  );
}
