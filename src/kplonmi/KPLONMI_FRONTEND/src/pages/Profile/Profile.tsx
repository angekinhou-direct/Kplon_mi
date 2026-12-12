import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useToast } from "@/context/ToastContext";
import { useHotkeys } from "@/hooks/useHotkeys";
import { setToken } from "@/api/session";
import { ROLE_LABEL, errMsg, fmtDate } from "@/api/format";
import type { User } from "@/api/types";
import Avatar from "@/components/Avatar";
import Modal from "@/components/Modal";
import ConfirmDialog from "@/components/ConfirmDialog";
import { Alert, Badge, Loading } from "@/components/Ui";
import type { PasswordForm, ProfileForm, QuestionForm, SecretForm } from "./Profile.types";
import { changePassword, changeSecret, deleteMyAccount, diff, formFromUser, getProfile, getSecretQuestion, startConversation, updateProfile, uploadProfileImage } from "./Profile.utils";
import { PLAN_LABEL } from "../Signup/Signup.utils";
import "./Profile.css";

export default function Profile() {
  const { id } = useParams();
  const { user: me, reload, signOut } = useAuth();
  const nav = useNavigate();
  const { success, error: toastError } = useToast();
  const own = !id || Number(id) === me?.id;

  const [other, setOther] = useState<User | null>(null);
  const [loading, setLoading] = useState(!own);
  const [err, setErr] = useState("");
  const user = own ? me : other;

  const [edit, setEdit] = useState(false);
  const [form, setForm] = useState<ProfileForm | null>(null);
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [formErr, setFormErr] = useState("");

  const [pwdOpen, setPwdOpen] = useState(false);
  const [pwd, setPwd] = useState<PasswordForm>({ old: "", next: "", confirm: "" });
  const [secOpen, setSecOpen] = useState(false);
  const [sec, setSec] = useState<SecretForm>({ which: 1, password: "", otherSecret: "", newSecret: "" });
  const [qOpen, setQOpen] = useState(false);
  const [qf, setQf] = useState<QuestionForm>({ which: 1, password: "", secret: "" });
  const [qAnswer, setQAnswer] = useState<string | null | undefined>(undefined);
  const [dlgErr, setDlgErr] = useState("");
  const [delOpen, setDelOpen] = useState(false);

  useEffect(() => {
    if (own) return setLoading(false);
    setLoading(true);
    getProfile(Number(id)).then((r) => setOther(r.data)).catch((e) => setErr(errMsg(e))).finally(() => setLoading(false));
  }, [id, own]);

  useEffect(() => {
    if (!photo) return setPreview(null);
    const u = URL.createObjectURL(photo);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [photo]);

  useHotkeys({ e: () => own && !edit && startEdit() }, own);

  const startEdit = () => { if (!me) return; setForm(formFromUser(me)); setPhoto(null); setFormErr(""); setEdit(true); };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    if (!me || !form) return;
    const changes: Record<string, unknown> = diff(me, form);
    setBusy(true);
    setFormErr("");
    try {
      if (photo) changes.profile_path = await uploadProfileImage(photo);
      if (!Object.keys(changes).length) { setEdit(false); return; }
      const r = await updateProfile(changes);
      if (!r.success) return setFormErr(r.message);
      if (r.token) setToken(r.token); // le username a changé : le token aussi
      await reload();
      setEdit(false);
      success("Profil mis à jour ✅");
    } catch (e2) {
      setFormErr(errMsg(e2));
    } finally {
      setBusy(false);
    }
  };

  const submitPwd = async (e: FormEvent) => {
    e.preventDefault();
    setDlgErr("");
    if (pwd.next !== pwd.confirm) return setDlgErr("Les deux nouveaux mots de passe diffèrent.");
    setBusy(true);
    try {
      const r = await changePassword(pwd.old, pwd.next);
      if (!r.success) return setDlgErr(r.message);
      setPwdOpen(false); setPwd({ old: "", next: "", confirm: "" });
      success("Mot de passe modifié ✅");
    } catch (e2) { setDlgErr(errMsg(e2)); } finally { setBusy(false); }
  };

  const submitSecret = async (e: FormEvent) => {
    e.preventDefault();
    if (!me) return;
    setDlgErr("");
    setBusy(true);
    try {
      const r = await changeSecret(me, sec);
      if (!r.success) return setDlgErr(r.message);
      setSecOpen(false); setSec({ which: 1, password: "", otherSecret: "", newSecret: "" });
      success("Phrase secrète modifiée ✅");
    } catch (e2) { setDlgErr(errMsg(e2)); } finally { setBusy(false); }
  };

  const submitQuestion = async (e: FormEvent) => {
    e.preventDefault();
    if (!me) return;
    setDlgErr(""); setQAnswer(undefined);
    setBusy(true);
    try {
      const r = await getSecretQuestion(me, qf);
      if (!r.success) return setDlgErr(r.message);
      setQAnswer(r.data ?? null);
    } catch (e2) { setDlgErr(errMsg(e2)); } finally { setBusy(false); }
  };

  const doDelete = async () => {
    setBusy(true);
    try {
      await deleteMyAccount();
      signOut();
      nav("/");
    } catch (e2) { toastError(errMsg(e2)); setBusy(false); }
  };

  const message = async () => {
    if (!user) return;
    try {
      const r = await startConversation(user.id);
      nav(`/conversations?c=${r.data.id}`);
    } catch (e2) { toastError(errMsg(e2)); }
  };

  if (loading) return <Loading variant="profile" />;
  if (err || !user) return <div className="container page"><Alert>{err || "Profil introuvable."}</Alert></div>;

  const f = (k: keyof ProfileForm) => ({ value: form?.[k] ?? "", onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form!, [k]: e.target.value } as ProfileForm) });
  const showIdentity = own || me?.acount_type === "admin";

  return (
    <div className="container page narrow-lg stack-lg">
      <div className="card profile-head">
        <Avatar path={edit && preview ? undefined : user.profile_path} name={user.username} size="xl" />
        <div className="grow stack-sm">
          <h1 className="mb-0">{user.username}</h1>
          <div className="row-wrap"><Badge tone="primary">{ROLE_LABEL[user.acount_type]}</Badge><Badge>{user.filiere}</Badge>{own && user.plan && <Badge tone="success">{PLAN_LABEL[user.plan]}</Badge>}</div>
          <span className="muted small">Membre depuis {fmtDate(user.created_at)}</span>
        </div>
        <div className="row-wrap">
          {own && !edit && <button className="btn btn-primary" onClick={startEdit} title="Raccourci : E">✏️ Modifier</button>}
          {!own && <button className="btn btn-primary" onClick={message}>💬 Envoyer un message</button>}
          {!own && <Link to="/conversations" className="btn">Retour</Link>}
        </div>
      </div>

      {own && edit && form && (
        <form className="card form" onSubmit={save}>
          <h2>Modifier mon profil</h2>
          {formErr && <Alert>{formErr}</Alert>}
          <div className="photo-edit">
            <Avatar path={preview ? null : user.profile_path} name={user.username} size="lg" />
            {preview && <img className="photo-preview photo-sm" src={preview} alt="Nouvelle photo" />}
            <div className="stack-sm"><label className="btn btn-sm" htmlFor="p-photo">📷 Changer la photo</label><input id="p-photo" className="sr-only" type="file" accept="image/*" onChange={(e) => setPhoto(e.target.files?.[0] ?? null)} /><span className="hint">5 Mo max.</span></div>
          </div>
          <div className="field"><label htmlFor="p-user">Nom d'utilisateur (public)</label><input id="p-user" className="input" {...f("username")} /><span className="hint">Si tu le changes, tu restes connecté.</span></div>
          <div className="form-row"><div className="field"><label>Prénom</label><input className="input" {...f("prenom")} /></div><div className="field"><label>Nom</label><input className="input" {...f("nom")} /></div></div>
          <div className="form-row"><div className="field"><label>Email</label><input className="input" type="email" {...f("email")} /></div><div className="field"><label>Téléphone</label><input className="input" type="tel" {...f("telephone")} /></div></div>
          <div className="form-row"><div className="field"><label>Filière</label><input className="input" {...f("filiere")} /></div>
            {user.acount_type === "mentoré" && <div className="field"><label>Formule</label><select className="select" {...f("plan")}>{Object.entries(PLAN_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></div>}</div>
          <div className="row"><button className="btn btn-primary" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer"}</button><button type="button" className="btn" onClick={() => setEdit(false)} disabled={busy}>Annuler</button></div>
        </form>
      )}

      {showIdentity && !edit && (
        <div className="card">
          <h2>Identité {own ? "(privée)" : ""}</h2>
          <p className="muted small">{own ? "Visible uniquement par toi et l'administrateur." : "Visible car tu es administrateur."}</p>
          <dl className="profile-id"><dt>Prénom</dt><dd>{user.prenom}</dd><dt>Nom</dt><dd>{user.nom}</dd><dt>Email</dt><dd>{user.email}</dd><dt>Téléphone</dt><dd>{user.telephone}</dd></dl>
        </div>
      )}

      {user.acount_type === "mentoré" && user.mentor && (
        <div className="card"><h3>Mon mentor</h3><Link to={`/profile/${user.mentor.id}`} className="row"><Avatar path={user.mentor.profile_path} name={user.mentor.username} /><strong>{user.mentor.username}</strong></Link></div>
      )}
      {user.acount_type === "mentor" && (user.mentores?.length ?? 0) > 0 && (
        <div className="card"><h3>Mes bacheliers ({user.mentores!.length})</h3><div className="row-wrap">{user.mentores!.map((m) => <Link key={m.id} to={`/profile/${m.id}`} className="row"><Avatar path={m.profile_path} name={m.username} size="sm" />{m.username}</Link>)}</div></div>
      )}

      {own && (
        <>
          <div className="card stack">
            <h2>Sécurité</h2>
            <div className="row-wrap"><button className="btn" onClick={() => { setDlgErr(""); setPwdOpen(true); }}>🔑 Changer mon mot de passe</button><button className="btn" onClick={() => { setDlgErr(""); setSecOpen(true); }}>🗝️ Changer une phrase secrète</button><button className="btn" onClick={() => { setDlgErr(""); setQAnswer(undefined); setQf({ which: 1, password: "", secret: "" }); setQOpen(true); }}>❓ Voir mes questions secrètes</button></div>
          </div>
          <div className="card danger-zone stack-sm">
            <h2>Zone dangereuse</h2>
            <p className="muted small">Ton compte sera anonymisé : tes données personnelles sont effacées, tes anciens messages restent sous « Utilisateur supprimé ». Action définitive.</p>
            {me?.acount_type === "admin" ? <Alert kind="info">Le compte administrateur ne peut pas être supprimé.</Alert> : <div><button className="btn btn-danger" onClick={() => setDelOpen(true)}>Supprimer mon compte</button></div>}
          </div>
        </>
      )}

      <Modal open={pwdOpen} title="Changer mon mot de passe" onClose={() => setPwdOpen(false)} footer={<><button className="btn" onClick={() => setPwdOpen(false)}>Annuler</button><button className="btn btn-primary" form="pwd-form" disabled={busy}>Enregistrer</button></>}>
        <form id="pwd-form" className="form" onSubmit={submitPwd}>{dlgErr && <Alert>{dlgErr}</Alert>}
          <input className="input" type="password" placeholder="Mot de passe actuel" autoComplete="current-password" required value={pwd.old} onChange={(e) => setPwd({ ...pwd, old: e.target.value })} />
          <input className="input" type="password" placeholder="Nouveau mot de passe" autoComplete="new-password" required minLength={8} value={pwd.next} onChange={(e) => setPwd({ ...pwd, next: e.target.value })} />
          <input className="input" type="password" placeholder="Confirmer" autoComplete="new-password" required value={pwd.confirm} onChange={(e) => setPwd({ ...pwd, confirm: e.target.value })} />
        </form>
      </Modal>

      <Modal open={secOpen} title="Changer une phrase secrète" onClose={() => setSecOpen(false)} footer={<><button className="btn" onClick={() => setSecOpen(false)}>Annuler</button><button className="btn btn-primary" form="sec-form" disabled={busy}>Enregistrer</button></>}>
        <form id="sec-form" className="form" onSubmit={submitSecret}>{dlgErr && <Alert>{dlgErr}</Alert>}
          <select className="select" value={sec.which} onChange={(e) => setSec({ ...sec, which: Number(e.target.value) as 1 | 2 })}><option value={1}>Phrase secrète n°1</option><option value={2}>Phrase secrète n°2</option></select>
          <input className="input" type="password" placeholder="Mot de passe" required value={sec.password} onChange={(e) => setSec({ ...sec, password: e.target.value })} />
          <input className="input" type="password" placeholder={`Phrase secrète n°${sec.which === 1 ? 2 : 1} actuelle`} required value={sec.otherSecret} onChange={(e) => setSec({ ...sec, otherSecret: e.target.value })} />
          <input className="input" type="password" placeholder="Nouvelle phrase secrète" required value={sec.newSecret} onChange={(e) => setSec({ ...sec, newSecret: e.target.value })} />
        </form>
      </Modal>

      <Modal open={qOpen} title="Voir une question secrète" onClose={() => setQOpen(false)} footer={<><button className="btn" onClick={() => setQOpen(false)}>Fermer</button><button className="btn btn-primary" form="q-form" disabled={busy}>Afficher</button></>}>
        <form id="q-form" className="form" onSubmit={submitQuestion}>{dlgErr && <Alert>{dlgErr}</Alert>}
          <p className="muted small mb-0">Pour protéger ton compte, donne ton mot de passe et la phrase secrète concernée.</p>
          <select className="select" value={qf.which} onChange={(e) => { setQf({ ...qf, which: Number(e.target.value) as 1 | 2 }); setQAnswer(undefined); }}><option value={1}>Phrase secrète n°1</option><option value={2}>Phrase secrète n°2</option></select>
          <input className="input" type="password" placeholder="Mot de passe" required autoComplete="current-password" value={qf.password} onChange={(e) => setQf({ ...qf, password: e.target.value })} />
          <input className="input" type="password" placeholder={`Phrase secrète n°${qf.which}`} required autoComplete="off" value={qf.secret} onChange={(e) => setQf({ ...qf, secret: e.target.value })} />
          {qAnswer !== undefined && <div className="alert alert-info" role="status"><div className="muted xs">Question de la phrase n°{qf.which}</div><strong>{qAnswer || "Aucune question n'a été définie pour cette phrase."}</strong></div>}
        </form>
      </Modal>

      <ConfirmDialog open={delOpen} danger busy={busy} title="Supprimer mon compte ?" message="Cette action est définitive. Tu seras déconnecté et ton compte anonymisé." confirmLabel="Oui, supprimer" onConfirm={doDelete} onCancel={() => setDelOpen(false)} />
    </div>
  );
}
