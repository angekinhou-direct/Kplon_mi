import { core } from "@/api/session";
import type { ApiEnvelope, Conversation, Group, GroupDetail, HubDoc, Message, PublicUser, User } from "@/api/types";
import type { Selection } from "./Conversations.types";

export const listGroups = () => core.post<ApiEnvelope<Group[]>>("group/mine");
export const listConversations = () => core.post<ApiEnvelope<Conversation[]>>("conv/list_user", { limit: 200 });
export const groupDetail = (id: number) => core.post<ApiEnvelope<GroupDetail>>("group/detail", { group_id: id });
export const searchUsers = (q: string) => core.post<ApiEnvelope<PublicUser[]>>("user/search", { q, limit: 15 });
export const openConversation = (userId: number) => core.post<ApiEnvelope<Conversation>>("conv/create", { receiver_id: userId });
export const findAdmin = () => core.post<ApiEnvelope<User[]>>("user/list", { acount_type: "admin", limit: 1 });
export const leaveConversation = (id: number) => core.post<ApiEnvelope<unknown>>("conv/leave", { conv_id: id });
export const leaveGroup = (id: number) => core.post<ApiEnvelope<unknown>>("group/leave", { group_id: id });
export const renameGroup = (id: number, name: string) => core.post<ApiEnvelope<Group>>("group/rename", { group_id: id, name });

/** Tous les messages d'une conversation/groupe (par pages), ou seulement ceux après `afterId` (rattrapage). */
export async function fetchMessages(sel: Selection, afterId?: number): Promise<Message[]> {
  const out: Message[] = [];
  const limit = 200;
  for (let page = 0; page < 10; page++) {
    const r = await core.post<ApiEnvelope<Message[]>>("message/list", {
      [sel.kind === "group" ? "group_id" : "conversation_id"]: sel.id,
      after_id: afterId ?? null, limit, offset: page * limit,
    });
    out.push(...r.data);
    if (r.data.length < limit) break;
  }
  return out;
}

/** Les fichiers envoyés dans la discussion (messages-fichiers), du plus récent au plus ancien. */
export async function listFileMessages(sel: Selection): Promise<Message[]> {
  const r = await core.post<ApiEnvelope<Message[]>>("message/list", {
    [sel.kind === "group" ? "group_id" : "conversation_id"]: sel.id, is_file_only: true, limit: 500,
  });
  return [...r.data].sort((a, b) => b.id - a.id);
}

/** Envoi d'un fichier : HTTP, puis le serveur le diffuse à tous (y compris à moi) par WebSocket. */
export function sendFiles(sel: Selection, files: File[], receiverIds: number[]) {
  const form = new FormData();
  files.forEach((f) => form.append("file", f));
  form.append("json_data", JSON.stringify({ id: sel.id, for_group: sel.kind === "group", receiver_id: receiverIds }));
  return core.upload<{ success: boolean }>("uploads/conv_group_docs", form);
}

export const listGroupHub = (groupId: number) => core.post<ApiEnvelope<HubDoc[]>>("hub/list", { group_id: groupId, source: "group", limit: 500 });
export function uploadGroupHub(groupId: number, files: File[]) {
  const form = new FormData();
  files.forEach((f) => form.append("file", f));
  form.append("json_data", JSON.stringify({ public: false, group_id: groupId }));
  return core.upload<{ success: boolean }>("uploads/public_group_docs_hub", form);
}
export const deleteHubDoc = (hubId: number) => core.post<ApiEnvelope<null>>("hub/delete", { hub_id: hubId });

export const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);

export const communityLabel = (g: Group) =>
  g.is_community ? { mentors: "Communauté des mentors", mentores: "Communauté des bacheliers", open: "Communauté ouverte" }[g.community_type ?? "open"] : null;
