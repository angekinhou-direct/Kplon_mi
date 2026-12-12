/**
 * Cache des profils publics (username + photo) : un seul appel groupé `user/by_ids`
 * pour tous les expéditeurs d'une page. Un compte supprimé n'est pas renvoyé :
 * `userName()` affiche alors « Utilisateur supprimé ».
 */
import { useEffect, useState } from "react";
import { core } from "./session";
import type { ApiEnvelope, PublicUser } from "./types";

const cache = new Map<number, PublicUser>();
const missing = new Set<number>();
const listeners = new Set<() => void>();

export const cacheUsers = (users: PublicUser[]) => {
  users.forEach((u) => cache.set(u.id, u));
  listeners.forEach((l) => l());
};

export async function ensureUsers(ids: Array<number | null | undefined>): Promise<void> {
  const todo = [...new Set(ids.filter((i): i is number => typeof i === "number"))].filter(
    (i) => !cache.has(i) && !missing.has(i)
  );
  for (let i = 0; i < todo.length; i += 200) {
    const chunk = todo.slice(i, i + 200);
    try {
      const r = await core.post<ApiEnvelope<PublicUser[]>>("user/by_ids", { ids: chunk });
      const found = new Set(r.data.map((u) => u.id));
      chunk.forEach((id) => !found.has(id) && missing.add(id));
      cacheUsers(r.data);
    } catch {
      /* au pire : « Utilisateur supprimé » affiché ; on réessaiera plus tard */
    }
  }
}

export const getUser = (id: number | null | undefined) => (id == null ? undefined : cache.get(id));
export const userName = (id: number | null | undefined, system = "Plateforme") =>
  id == null ? system : cache.get(id)?.username ?? "Utilisateur supprimé";

/** Charge les profils manquants et re-rend quand ils arrivent. */
export function useUsers(ids: Array<number | null | undefined>): (id: number | null | undefined) => PublicUser | undefined {
  const [, force] = useState(0);
  const key = ids.filter((i) => typeof i === "number").sort().join(",");
  useEffect(() => {
    const l = () => force((n) => n + 1);
    listeners.add(l);
    return () => void listeners.delete(l);
  }, []);
  useEffect(() => {
    ensureUsers(ids);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return getUser;
}
