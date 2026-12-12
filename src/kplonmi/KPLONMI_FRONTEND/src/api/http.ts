/**
 * FETCH DE BASE — tout le réseau du front part d'ici.
 *
 *   fetchGet   : GET
 *   fetchPost  : POST (JSON, ou FormData pour les envois de fichiers, ou réponse « blob »)
 *
 * Les autres fonctions se construisent AUTOUR de ces deux-là :
 *   fetchGetAuth / fetchPostAuth  = base + en-tête Authorization
 *   fetchUpload                   = fetchPostAuth avec un FormData
 *   fetchBlob                     = fetchPostAuth qui renvoie un Blob (téléchargements)
 * Le lanceur avec rechargement automatique du token est dans session.ts (callApi).
 */
import { apiBase } from "@/config/config";

export class ApiError extends Error {
  status: number;
  code?: string;
  detail: unknown;
  constructor(status: number, message: string, detail?: unknown, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.code = code;
  }
  get isTokenExpired() {
    return this.status === 401 && this.detail === "TOKEN_EXPIRED";
  }
}

/** Transforme n'importe quelle forme de `detail` du backend en phrase française lisible. */
function messageFrom(status: number, data: any): { message: string; code?: string } {
  const d = data?.detail ?? data;
  if (status === 429) return { message: "Trop de requêtes en peu de temps. Patientez une minute puis réessayez." };
  if (typeof d === "string") {
    if (d === "TOKEN_EXPIRED" || d === "TOKEN_TOO_OLD") return { message: "Votre session a expiré. Reconnectez-vous." };
    if (/Token|Authorization|Compte introuvable/i.test(d)) return { message: "Session invalide. Reconnectez-vous." };
    return { message: d };
  }
  if (Array.isArray(d) && d.length) return { message: "Données invalides : " + (d[0]?.msg ?? "vérifiez le formulaire") };
  if (d && typeof d === "object") {
    if (d.message) return { message: String(d.message), code: d.code };
    if (d.error) return { message: String(d.error) };
  }
  if (data?.message) return { message: String(data.message) };
  return { message: `Erreur ${status}` };
}

type Opts = { headers?: HeadersInit; as?: "json" | "blob" };

async function request<T>(method: "GET" | "POST", path: string, body: unknown, opts: Opts = {}): Promise<T> {
  const headers = new Headers(opts.headers);
  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body; // le navigateur fixe lui-même le Content-Type (multipart + boundary)
  } else if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    payload = JSON.stringify(body);
  }

  let res: Response;
  try {
    res = await fetch(apiBase() + path, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, "Impossible de joindre le serveur. Vérifiez votre connexion.");
  }

  if (!res.ok) {
    let data: any = null;
    try {
      data = await res.json();
    } catch {
      /* corps non JSON */
    }
    const { message, code } = messageFrom(res.status, data);
    throw new ApiError(res.status, message, data?.detail ?? data, code);
  }
  if (opts.as === "blob") return (await res.blob()) as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : null) as T;
}

// ---- LES DEUX BASES -------------------------------------------------------------------
export const fetchGet = <T>(path: string, opts?: Opts) => request<T>("GET", path, undefined, opts);
export const fetchPost = <T>(path: string, body?: unknown, opts?: Opts) => request<T>("POST", path, body ?? {}, opts);

// ---- Construites autour ----------------------------------------------------------------
export const authHeaders = (token: string): HeadersInit => ({ Authorization: `Bearer ${token}` });

export const fetchGetAuth = <T>(path: string, token: string) => fetchGet<T>(path, { headers: authHeaders(token) });

export const fetchPostAuth = <T>(path: string, body: unknown, token: string) =>
  fetchPost<T>(path, body, { headers: authHeaders(token) });

export const fetchUpload = <T>(path: string, form: FormData, token: string) => fetchPostAuth<T>(path, form, token);

export const fetchBlob = (path: string, body: unknown, token: string) =>
  fetchPost<Blob>(path, body, { headers: authHeaders(token), as: "blob" });
