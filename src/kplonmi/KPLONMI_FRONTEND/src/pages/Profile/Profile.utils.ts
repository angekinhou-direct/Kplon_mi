import { fetchPost } from "@/api/http";
import { core } from "@/api/session";
import type { ApiEnvelope, AuthResult, User } from "@/api/types";
import { changeSecret as apiChangeSecret, getSecretQuestion as apiGetQuestion, type Identity } from "@/api/accountSecrets";
import type { ProfileForm, QuestionForm, SecretForm } from "./Profile.types";

export const formFromUser = (u: User): ProfileForm => ({
  username: u.username, nom: u.nom ?? "", prenom: u.prenom ?? "", email: u.email ?? "",
  telephone: u.telephone ?? "", filiere: u.filiere, plan: (u.plan ?? "free") as ProfileForm["plan"],
});

/** Seuls les champs réellement modifiés sont envoyés (le backend fait une mise à jour partielle). */
export function diff(u: User, f: ProfileForm): Partial<ProfileForm> {
  const before = formFromUser(u);
  const out: Partial<ProfileForm> = {};
  (Object.keys(f) as (keyof ProfileForm)[]).forEach((k) => {
    if (f[k] !== before[k] && !(k === "plan" && u.acount_type !== "mentoré")) (out as any)[k] = typeof f[k] === "string" ? (f[k] as string).trim() : f[k];
  });
  return out;
}

export const getProfile = (id: number) => core.post<ApiEnvelope<User>>("user/get", { user_id: id });

export const updateProfile = (changes: Record<string, unknown>) => core.post<ApiEnvelope<User>>("user/update", changes);

export async function uploadProfileImage(file: File): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const r = await fetchPost<{ success: boolean; name: string }>("/auth/uploads/profile_img", form);
  return r.name;
}

export const changePassword = (oldPassword: string, newPassword: string) =>
  core.post<ApiEnvelope<null>>("user/change_password", { old_password: oldPassword, new_password: newPassword });

/** Identité demandée par les routes publiques de secrets : celle du compte connecté. */
export const identityOf = (u: User): Identity => ({ username: u.username, identifier: u.email ?? u.telephone ?? "" });

export const changeSecret = (user: User, f: SecretForm) =>
  apiChangeSecret(identityOf(user), f.which, f.password, f.otherSecret, f.newSecret);

/** « Question par le secret » : mot de passe + la phrase secrète => sa question (indice). */
export const getSecretQuestion = (user: User, f: QuestionForm) =>
  apiGetQuestion(identityOf(user), f.which, f.password, f.secret);

export const deleteMyAccount = () => core.post<ApiEnvelope<null>>("user/delete", {});

export const startConversation = (userId: number) =>
  core.post<ApiEnvelope<{ id: number }>>("conv/create", { receiver_id: userId });
