import type { Identity } from "@/api/accountSecrets";
import { changeSecret, getSecretQuestion, resetPassword } from "@/api/accountSecrets";
import type { ResetForm } from "./Reset.types";

export const EMPTY: ResetForm = {
  username: "", identifier: "", password: "", secret1: "", secret2: "", newPassword: "", confirm: "",
  which: 1, secret: "", other: "", newSecret: "",
};

export const identity = (f: ResetForm): Identity => ({ username: f.username, identifier: f.identifier });

export function runReset(tab: "password" | "secret", f: ResetForm) {
  return tab === "password"
    ? resetPassword(identity(f), f.secret1, f.secret2, f.newPassword)
    : changeSecret(identity(f), f.which, f.password, f.other, f.newSecret);
}

export const runQuestion = (f: ResetForm) => getSecretQuestion(identity(f), f.which, f.password, f.secret);

export const passwordProblem = (f: ResetForm, min = 8) =>
  f.newPassword.length < min ? `${min} caractères minimum.` : f.newPassword !== f.confirm ? "Les deux mots de passe diffèrent." : null;
