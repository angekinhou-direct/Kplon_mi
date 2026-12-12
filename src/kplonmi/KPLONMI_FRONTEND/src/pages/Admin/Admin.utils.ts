import { core } from "@/api/session";
import type { ApiEnvelope, Group, GroupDetail, HubDoc, Question, User } from "@/api/types";
import type { GroupKind } from "./Admin.types";

// ---- utilisateurs ----
export const listUsers = () => core.post<ApiEnvelope<User[]>>("user/list", { limit: 1000 });
export const deleteUser = (id: number) => core.post<ApiEnvelope<null>>("user/delete", { user_id: id });

// ---- groupes ----
export const listAllGroups = () => core.post<ApiEnvelope<Group[]>>("group/list", { limit: 1000 });
export const getGroupDetail = (id: number) => core.post<ApiEnvelope<GroupDetail>>("group/detail", { group_id: id });
export const deleteGroup = (id: number) => core.post<ApiEnvelope<unknown>>("group/delete", { group_id: id });
export const renameGroup = (id: number, name: string) => core.post<ApiEnvelope<Group>>("group/rename", { group_id: id, name });
export const addUsers = (groupId: number, userIds: number[]) => core.post<ApiEnvelope<unknown>>("group/add_users", { group_id: groupId, user_ids: userIds });
export const removeUsers = (groupId: number, userIds: number[]) => core.post<ApiEnvelope<unknown>>("group/remove_users", { group_id: groupId, user_ids: userIds, delete_if_empty: false });
export const moveUser = (userId: number, from: number, to: number) => core.post<ApiEnvelope<unknown>>("group/move_user", { user_id: userId, from_id: from, to_id: to, delete_source_if_empty: false });
export const addMentor = (groupId: number, mentorId: number, replace: boolean) => core.post<ApiEnvelope<unknown>>("group/add_mentor", { group_id: groupId, mentor_id: mentorId, replace_mentor: replace });

export function createGroup(name: string, kind: GroupKind, mentorId: number | null) {
  const community = kind !== "mentoring";
  return core.post<ApiEnvelope<Group>>("group/create", {
    name, is_community: community, community_type: community ? kind : null, mentor_id: community ? null : mentorId,
  });
}

// ---- hub ----
export const listAllHub = () => core.post<ApiEnvelope<HubDoc[]>>("hub/list", { limit: 1000 });
export const deleteHubDoc = (id: number) => core.post<ApiEnvelope<null>>("hub/delete", { hub_id: id });
export function uploadHub(files: File[], target: "public" | number) {
  const form = new FormData();
  files.forEach((f) => form.append("file", f));
  form.append("json_data", JSON.stringify(target === "public" ? { public: true } : { public: false, group_id: target }));
  return core.upload<{ success: boolean }>("uploads/public_group_docs_hub", form);
}

// ---- questionnaires ----
export const listAllQuestions = () => core.post<ApiEnvelope<Question[]>>("question/managed");
export const closeQuestion = (id: number) => core.post<ApiEnvelope<unknown>>("question/close", { question_id: id });
export const deleteQuestion = (id: number) => core.post<ApiEnvelope<null>>("question/delete", { question_id: id });

export const KIND_LABEL: Record<string, string> = { mentoring: "Groupe de mentorat", mentors: "Communauté des mentors", mentores: "Communauté des bacheliers", open: "Communauté ouverte" };
export const groupKindLabel = (g: Group) => (g.is_community ? KIND_LABEL[g.community_type ?? "open"] : KIND_LABEL.mentoring);
