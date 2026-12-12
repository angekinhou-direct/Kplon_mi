import type { HubDoc } from "@/api/types";

export type SortKey = "recent" | "old" | "name";
export type HubItem = HubDoc & { name: string };
