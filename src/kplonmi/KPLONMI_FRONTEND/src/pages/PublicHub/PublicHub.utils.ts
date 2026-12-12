import { core } from "@/api/session";
import { displayName } from "@/api/format";
import type { ApiEnvelope, HubDoc, User } from "@/api/types";
import type { HubItem, SortKey } from "./PublicHub.types";

export const listPublicDocs = () => core.post<ApiEnvelope<HubDoc[]>>("hub/list", { source: "public", limit: 500 });

export function uploadPublicDocs(files: File[]) {
  const form = new FormData();
  files.forEach((f) => form.append("file", f));
  form.append("json_data", JSON.stringify({ public: true }));
  return core.upload<{ success: boolean; names: Record<string, { original_name: string; success: boolean }> }>("uploads/public_group_docs_hub", form);
}

export const deleteDoc = (hubId: number) => core.post<ApiEnvelope<null>>("hub/delete", { hub_id: hubId });

/** Le hub public est ouvert à tout membre connecté (lecture et publication). Supprimer : l'auteur ou l'admin. */
export const canPublish = (u: User | null) => !!u;
export const canDelete = (u: User | null, d: HubDoc) => !!u && (u.acount_type === "admin" || u.id === d.sender_id);

export function toItems(docs: HubDoc[]): HubItem[] {
  return docs.map((d) => ({ ...d, name: displayName(d.path) }));
}

export function filterSort(items: HubItem[], q: string, sort: SortKey, senderId: number | null, nameOf: (id: number) => string): HubItem[] {
  const s = q.trim().toLowerCase();
  const out = items.filter((d) => (!s || d.name.toLowerCase().includes(s) || nameOf(d.sender_id).toLowerCase().includes(s)) && (senderId == null || d.sender_id === senderId));
  out.sort((a, b) => (sort === "name" ? a.name.localeCompare(b.name) : sort === "old" ? a.id - b.id : b.id - a.id));
  return out;
}
