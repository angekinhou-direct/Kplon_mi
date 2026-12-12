/**
 * Session : stockage du token + LANCEUR `callApi` qui recharge automatiquement le token expiré.
 *
 *   const data = await callApi((token) => fetchPostAuth("/core/user/me", {}, token));
 *
 *  1. avant l'appel : si le token expire dans moins de 60 s, il est rafraîchi ;
 *  2. si le serveur répond TOKEN_EXPIRED : rafraîchissement puis UN nouvel essai ;
 *  3. si le rafraîchissement échoue : la session est effacée et l'événement « kplonmi:logout » est émis.
 */
import { ApiError, fetchPost, fetchPostAuth, fetchUpload, fetchBlob } from "./http";
import type { AuthResult } from "./types";

const KEY = "kplonmi.token";
const REMEMBER = "kplonmi.remember";
export const LOGOUT_EVENT = "kplonmi:logout";

function store(): Storage {
  return localStorage.getItem(REMEMBER) === "0" ? sessionStorage : localStorage;
}

export function getToken(): string | null {
  return localStorage.getItem(KEY) ?? sessionStorage.getItem(KEY);
}

export function setToken(token: string, remember = localStorage.getItem(REMEMBER) !== "0") {
  localStorage.setItem(REMEMBER, remember ? "1" : "0");
  localStorage.removeItem(KEY);
  sessionStorage.removeItem(KEY);
  store().setItem(KEY, token);
}

export function clearSession() {
  localStorage.removeItem(KEY);
  sessionStorage.removeItem(KEY);
}

/** Date d'expiration (secondes UNIX) lue dans le JWT, sans vérifier la signature. */
export function tokenExpiry(token: string): number | null {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const json = JSON.parse(atob(payload));
    return typeof json.exp === "number" ? json.exp : null;
  } catch {
    return null;
  }
}

let refreshing: Promise<string> | null = null;

/** Échange le token (même expiré depuis peu) contre un neuf. Un seul rafraîchissement à la fois. */
export function refreshToken(): Promise<string> {
  if (refreshing) return refreshing;
  const old = getToken();
  if (!old) return Promise.reject(new ApiError(401, "Non connecté."));
  refreshing = fetchPost<AuthResult & { token: string }>("/auth/token/refresh", { token: old })
    .then((r) => {
      if (!r?.token) throw new ApiError(401, "Session expirée.");
      setToken(r.token);
      return r.token;
    })
    .catch((e) => {
      clearSession();
      window.dispatchEvent(new Event(LOGOUT_EVENT));
      throw e;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function validToken(): Promise<string> {
  const t = getToken();
  if (!t) {
    window.dispatchEvent(new Event(LOGOUT_EVENT));
    throw new ApiError(401, "Non connecté.");
  }
  const exp = tokenExpiry(t);
  if (exp !== null && exp - Date.now() / 1000 < 60) return refreshToken();
  return t;
}

/** LE lanceur : exécute `fn(token)` et gère l'expiration du token. */
export async function callApi<T>(fn: (token: string) => Promise<T>): Promise<T> {
  let token = await validToken();
  try {
    return await fn(token);
  } catch (e) {
    if (e instanceof ApiError && e.isTokenExpired) {
      token = await refreshToken();
      return fn(token);
    }
    if (e instanceof ApiError && e.status === 401) {
      clearSession();
      window.dispatchEvent(new Event(LOGOUT_EVENT));
    }
    throw e;
  }
}

// ---- Raccourcis : routes protégées /core/... ---------------------------------------------
export const core = {
  post: <T = any>(route: string, body: unknown = {}) =>
    callApi((t) => fetchPostAuth<T>(`/core/${route}`, body, t)),
  upload: <T = any>(route: string, form: FormData) => callApi((t) => fetchUpload<T>(`/core/${route}`, form, t)),
  blob: (route: string, body: unknown) => callApi((t) => fetchBlob(`/core/${route}`, body, t)),
};
