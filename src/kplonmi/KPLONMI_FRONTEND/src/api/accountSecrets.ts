/**
 * Mot de passe et phrases secrètes : routes PUBLIQUES (elles redemandent l'identité, pas de token).
 * Partagé par la page /reset et par la page Profil.
 */
import { fetchPost } from "./http";
import type { AuthResult } from "./types";

export interface Identity {
  username: string;
  identifier: string; // email ou téléphone, celui de l'inscription
}

/** Le backend a un champ is_mail : vrai si l'identifiant est un email, faux si c'est un téléphone. */
export const isEmail = (s: string) => s.includes("@");

const ident = (i: Identity) => ({ username: i.username.trim(), tel_or_email: i.identifier.trim(), is_mail: isEmail(i.identifier) });

/** Mot de passe oublié : on prouve son identité avec les DEUX phrases secrètes. */
export const resetPassword = (i: Identity, secret1: string, secret2: string, newPassword: string) =>
  fetchPost<AuthResult>("/auth/reset-password", { ...ident(i), secret1, secret2, new_password: newPassword });

/** Changer une phrase secrète : mot de passe + l'AUTRE phrase secrète. */
export const changeSecret = (i: Identity, which: 1 | 2, password: string, otherSecret: string, newSecret: string) =>
  which === 1
    ? fetchPost<AuthResult>("/auth/reset-secret1", { ...ident(i), password, secret2: otherSecret, new_secret1: newSecret })
    : fetchPost<AuthResult>("/auth/reset-secret2", { ...ident(i), password, secret1: otherSecret, new_secret2: newSecret });

/** Retrouver la question (l'indice) d'une phrase secrète : mot de passe + cette phrase secrète. */
export const getSecretQuestion = (i: Identity, which: 1 | 2, password: string, secret: string) =>
  fetchPost<{ success: boolean; data: string | null; message: string }>(`/auth/get_secret_question${which}`, {
    ...ident(i), password, [`secret${which}`]: secret,
  });
