import { apiBase } from "@/config/config";
import { ApiError } from "./http";

/** Les dates du backend n'ont parfois pas de fuseau (relues de SQLite) : on les lit comme de l'UTC. */
export function parseDate(s: string | null | undefined): Date | null {
  if (!s) return null;
  const hasTz = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
  const d = new Date(hasTz ? s : s + "Z");
  return isNaN(d.getTime()) ? null : d;
}

export const fmtTime = (s: string | null | undefined) =>
  parseDate(s)?.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }) ?? "";

export const fmtDate = (s: string | null | undefined) =>
  parseDate(s)?.toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" }) ?? "";

export const fmtDateTime = (s: string | null | undefined) => (s ? `${fmtDate(s)} ${fmtTime(s)}` : "");

export function dayLabel(s: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return "";
  const today = new Date();
  const yesterday = new Date(Date.now() - 86400000);
  if (d.toDateString() === today.toDateString()) return "Aujourd'hui";
  if (d.toDateString() === yesterday.toDateString()) return "Hier";
  return d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });
}

export function timeAgo(s: string | null | undefined): string {
  const d = parseDate(s);
  if (!d) return "jamais";
  const sec = Math.max(0, (Date.now() - d.getTime()) / 1000);
  if (sec < 60) return "à l'instant";
  if (sec < 3600) return `il y a ${Math.floor(sec / 60)} min`;
  if (sec < 86400) return `il y a ${Math.floor(sec / 3600)} h`;
  return `il y a ${Math.floor(sec / 86400)} j`;
}

export const avatarUrl = (path: string | null | undefined) =>
  `${apiBase()}/auth/avatar/${encodeURIComponent(path || "default")}`;

/** Nom lisible d'un fichier stocké (`dossier--uuid__rapport.pdf` => `rapport.pdf`). */
export function displayName(path: string | null | undefined): string {
  if (!path) return "Fichier";
  const i = path.indexOf("__");
  return i >= 0 ? path.slice(i + 2) : "Fichier";
}

export const errMsg = (e: unknown): string =>
  e instanceof ApiError ? e.message : e instanceof Error ? e.message : "Une erreur est survenue.";

export const ROLE_LABEL: Record<string, string> = { admin: "Administrateur", mentor: "Mentor", "mentoré": "Bachelier" };

export const initials = (name: string) => (name || "?").slice(0, 2).toUpperCase();
