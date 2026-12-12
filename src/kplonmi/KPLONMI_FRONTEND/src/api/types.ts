/** Types partagés (reflet des réponses du backend). */

export type Role = "admin" | "mentor" | "mentoré";
export type Plan = "free" | "standard" | "premium";
export type CommunityType = "mentors" | "mentores" | "open";

export interface PublicUser {
  id: number;
  username: string;
  profile_path: string | null;
  filiere: string;
  acount_type: Role;
  created_at?: string;
}

/** Profil complet : nom/prénom/email/téléphone seulement pour soi-même et l'admin. */
export interface User extends PublicUser {
  nom?: string;
  prenom?: string;
  email?: string;
  telephone?: string;
  plan: Plan | null;
  mentor_id: number | null;
  is_deleted?: boolean;
  mentor?: User | null;
  mentores?: User[];
}

export interface Group {
  id: number;
  name: string;
  is_community: boolean;
  community_type: CommunityType | null;
  is_full: boolean;
  n_member: number;
  mentor_id: number | null;
  mentores_ids: number[];
  created_at: string | null;
  updated_at: string | null;
}

export interface GroupDetail {
  group: Group;
  mentor: PublicUser | null;
  members: PublicUser[];
  members_listed: boolean;
}

export interface Conversation {
  id: number;
  sender_id: number;
  receiver_id: number;
  peer_id?: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface Message {
  id: number;
  content: string;
  source: "group" | "user";
  is_file: boolean;
  path: string | null;
  sender_id: number | null; // null = message système
  receiver_ids: number[];
  conversation_id: number | null;
  group_id: number | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface HubDoc {
  id: number;
  path: string | null;
  source: "group" | "public";
  sender_id: number;
  group_id: number | null;
  created_at: string | null;
  updated_at: string | null;
}

export type QuestionKind = "rating" | "choice" | "text";

export interface QuestionItem {
  id: string;
  text: string;
  kind: QuestionKind;
  choices?: string[] | null;
  required: boolean;
}

export interface Question {
  id: number;
  title: string;
  owner_id: number;
  group_id: number | null;
  period: string | null;
  is_open: boolean;
  content: { items: QuestionItem[] } | null;
  created_at: string | null;
  updated_at: string | null;
  // champs ajoutés par /question/available et /question/managed
  can_answer?: boolean;
  has_responded?: boolean;
  group_name?: string;
  owner?: PublicUser | null;
  n_responses?: number;
  min_for_results?: number;
}

export interface QuestionResultItem {
  id: string;
  text: string;
  kind: QuestionKind;
  n: number;
  average?: number | null;
  distribution?: Record<string, number>;
  counts?: Record<string, number>;
  comments?: string[];
}

export interface QuestionResults {
  n_responses: number;
  items: QuestionResultItem[];
}

export interface ApiEnvelope<T> {
  success: boolean;
  data: T;
  message: string;
  token?: string | null;
  code?: string;
}

export interface AuthResult {
  success: boolean;
  token: string | null;
  message: string;
  code?: string;
}

export interface SignupGroup {
  id: number;
  name: string;
  n_member: number;
  rest: number;
  is_full: boolean;
  mentor_id: number | null;
  mentor: PublicUser | null;
  members: PublicUser[];
}

export interface SignupMentor {
  mentor: PublicUser;
  mentor_id: number;
  rest: number;
  size: number;
  groups: SignupGroup[];
}

export interface SignupOptions {
  mentors: SignupMentor[];
  groups_without_mentor: SignupGroup[];
}

export interface ApiStatus {
  admin_exists: boolean;
  max_group: number;
  max_groups_per_mentor: number;
  group_name_max: number;
  password_min_len: number;
  min_responses_for_results: number;
  token_lifetime: number;
}
