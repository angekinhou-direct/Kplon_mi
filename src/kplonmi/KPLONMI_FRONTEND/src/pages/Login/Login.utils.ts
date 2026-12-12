import { fetchPost } from "@/api/http";
import type { AuthResult } from "@/api/types";
import type { LoginInput } from "./Login.types";

import { isEmail } from "@/api/accountSecrets";

export const login = (i: LoginInput) =>
  fetchPost<AuthResult>("/auth/login", {
    username: i.username.trim(),
    tel_or_email: i.identifier.trim(),
    is_mail: isEmail(i.identifier),
    password: i.password,
    admin_password: i.adminPassword || null,
  });

/** Le serveur répond « informations manquantes » quand un compte admin n'a pas donné son mot de passe admin. */
export const needsAdminPassword = (message: string) => /manquantes/i.test(message);
