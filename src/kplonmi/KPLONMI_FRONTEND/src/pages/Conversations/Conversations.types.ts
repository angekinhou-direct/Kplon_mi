import type { Message } from "@/api/types";

export type Kind = "group" | "conv";
export interface Selection { kind: Kind; id: number }
export const keyOf = (s: Selection) => `${s.kind === "group" ? "g" : "c"}:${s.id}`;
export const keyOfMessage = (m: Message) => (m.group_id != null ? `g:${m.group_id}` : `c:${m.conversation_id}`);

/** Message écrit mais pas encore confirmé par le serveur (réseau coupé, ou accusé non reçu). */
export interface Pending {
  client_id: string;
  key: string;
  kind: Kind;
  targetId: number;
  content: string;
  status: "queued" | "sent" | "failed";
  at: string;
}

export type PaneTab = "chat" | "hub";
