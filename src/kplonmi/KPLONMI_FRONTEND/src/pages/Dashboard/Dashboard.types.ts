import type { Group, PublicUser } from "@/api/types";

interface Base { since_days: number; min_group_size: number; max_group: number; min_responses: number }

export interface MemberRow { user: PublicUser; is_mentor: boolean; messages_total: number; messages_recent: number; last_at: string | null; inactive: boolean }
export interface GroupReport {
  group: Group; members: MemberRow[]; messages_recent: number; messages_total: number; inactive_count: number;
  questions: { total: number; open: number };
  satisfaction: { question_id: number; title: string; period: string | null; average: number; n_responses: number } | null;
}
export interface DashMentor extends Base { role: "mentor"; groups: GroupReport[] }
export interface DashMentee extends Base {
  role: "mentore";
  groups: { group: Group; my_messages_total: number; my_messages_recent: number; my_last_at: string | null; group_messages_recent: number }[];
  pending_questions: number; conversations: number;
}
export interface DashAdmin extends Base {
  role: "admin";
  stats: {
    users: Record<string, number>;
    groups: { mentoring: number; communities: number; without_mentor: number; full: number; below_min: number };
    messages: { total: number; recent: number; files: number };
    conversations: number; hub: { public: number; group: number };
    questions: { total: number; open: number; responses: number };
    inactive: Record<string, PublicUser[]>;
  };
  alerts: { kind: "no_mentor" | "small_group"; group_id: number; group_name: string; n_member?: number }[];
}
export type DashData = DashMentor | DashMentee | DashAdmin;
