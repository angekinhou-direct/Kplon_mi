import type { Plan } from "@/api/types";

export interface ProfileForm {
  username: string;
  nom: string;
  prenom: string;
  email: string;
  telephone: string;
  filiere: string;
  plan: Plan;
}

export interface PasswordForm {
  old: string;
  next: string;
  confirm: string;
}

export interface SecretForm {
  which: 1 | 2;
  password: string;
  otherSecret: string;
  newSecret: string;
}

export interface QuestionForm {
  which: 1 | 2;
  password: string;
  secret: string;
}
