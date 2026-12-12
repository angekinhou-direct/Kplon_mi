import type { Plan } from "@/api/types";

export type SignupRole = "mentor" | "mentoré";

export interface AccountForm {
  nom: string;
  prenom: string;
  username: string;
  email: string;
  telephone: string;
  filiere: string;
  plan: Plan;
  password: string;
  password2: string;
}

export interface SecretsForm {
  secret: string;
  secretQuestion: string;
  secret2: string;
  secretQuestion2: string;
}

/** Choix de placement : un groupe existant, ou la création d'un groupe (seulement si aucun n'est disponible). */
export type Placement =
  | { kind: "group"; groupId: number; mentorId: number | null }
  | { kind: "new"; name: string }
  | null;
