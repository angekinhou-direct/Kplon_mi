import { fetchGet, fetchPost } from "@/api/http";
import type { ApiEnvelope, ApiStatus, AuthResult, SignupOptions } from "@/api/types";
import type { AccountForm, Placement, SecretsForm, SignupRole } from "./Signup.types";

export const EMPTY_ACCOUNT: AccountForm = {
  nom: "", prenom: "", username: "", email: "", telephone: "", filiere: "", plan: "free", password: "", password2: "",
};
export const EMPTY_SECRETS: SecretsForm = { secret: "", secretQuestion: "", secret2: "", secretQuestion2: "" };

export const PLAN_LABEL: Record<string, string> = {
  free: "Essai gratuit (1 mois)",
  standard: "Moyen (~500 FCFA/mois)",
  premium: "Premium (~700 FCFA/mois)",
};

export const getSignupOptions = () => fetchPost<ApiEnvelope<SignupOptions>>("/auth/signup_options", {});
export const getApiStatus = () => fetchGet<ApiEnvelope<ApiStatus>>("/auth/status");

export async function uploadProfile(file: File): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const r = await fetchPost<{ success: boolean; name: string }>("/auth/uploads/profile_img", form);
  return r.name;
}

export function validateAccount(a: AccountForm, minPwd = 8): Record<string, string> {
  const e: Record<string, string> = {};
  if (!a.prenom.trim()) e.prenom = "Prénom obligatoire.";
  if (!a.nom.trim()) e.nom = "Nom obligatoire.";
  if (!/^[A-Za-z0-9_.-]{3,30}$/.test(a.username)) e.username = "3 à 30 caractères : lettres, chiffres, . _ -";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(a.email)) e.email = "Email invalide.";
  if (!/^[0-9+()\-. ]{6,30}$/.test(a.telephone)) e.telephone = "Téléphone invalide.";
  if (!a.filiere.trim()) e.filiere = "Filière obligatoire.";
  if (a.password.length < minPwd) e.password = `${minPwd} caractères minimum.`;
  if (a.password !== a.password2) e.password2 = "Les mots de passe diffèrent.";
  return e;
}

export function validateSecrets(s: SecretsForm): Record<string, string> {
  const e: Record<string, string> = {};
  if (!s.secret.trim()) e.secret = "Phrase secrète n°1 obligatoire.";
  if (!s.secret2.trim()) e.secret2 = "Phrase secrète n°2 obligatoire.";
  if (s.secret.trim() && s.secret.trim() === s.secret2.trim()) e.secret2 = "Choisissez deux phrases différentes.";
  return e;
}

export function createAccount(role: SignupRole | "admin", a: AccountForm, s: SecretsForm, placement: Placement, profilePath: string | null, adminPassword?: string) {
  const body: Record<string, unknown> = {
    nom: a.nom.trim(), prenom: a.prenom.trim(), username: a.username.trim(), email: a.email.trim(),
    telephone: a.telephone.trim(), filiere: a.filiere.trim(),
    plan: role === "mentoré" ? a.plan : role === "admin" ? "premium" : "free",
    password: a.password,
    secret: s.secret, secret_question: s.secretQuestion || null,
    secret2: s.secret2, secret_question2: s.secretQuestion2 || null,
    acount_type: role,
    profile_path: profilePath,
  };
  if (role === "admin") body.admin_password = adminPassword;
  if (placement?.kind === "group") {
    body.group_id = [placement.groupId];
    if (role === "mentoré" && placement.mentorId != null) body.mentor_id = placement.mentorId;
  } else if (placement?.kind === "new") {
    body.new_group_name = placement.name.trim();
  }
  return fetchPost<AuthResult>("/auth/create_account", body);
}
