export type ResetTab = "password" | "secret" | "question";

export interface ResetForm {
  username: string;
  identifier: string;
  password: string;
  secret1: string;
  secret2: string;
  newPassword: string;
  confirm: string;
  which: 1 | 2;
  secret: string; // la phrase secrète donnée (onglet « question »)
  other: string;  // l'autre phrase secrète (onglet « changer une phrase »)
  newSecret: string;
}
