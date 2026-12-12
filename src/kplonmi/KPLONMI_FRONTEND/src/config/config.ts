/**
 * Configuration du front, lue dans /config.json (dossier public/, modifiable sans recompiler).
 *  - projectName      : nom affiché partout
 *  - apiUrl / apiPort : serveur de l'API. Absents (ou vides) => les requêtes deviennent simplement /api/...
 *  - apiPrefix        : préfixe des routes (/api par défaut)
 *  - allowAdminSignup : active la page cachée /admin/setup de création du compte administrateur
 */
export interface AppConfig {
  projectName: string;
  tagline: string;
  apiUrl: string;
  apiPort: number | null;
  apiPrefix: string;
  allowAdminSignup: boolean;
  supportEmail: string;
}

export const DEFAULT_CONFIG: AppConfig = {
  projectName: "KPLON MI",
  tagline: "Le mentorat entre étudiants, simplement.",
  apiUrl: "",
  apiPort: null,
  apiPrefix: "/api",
  allowAdminSignup: false,
  supportEmail: "",
};

let current: AppConfig = { ...DEFAULT_CONFIG };

export async function loadConfig(): Promise<AppConfig> {
  try {
    const res = await fetch("/config.json", { cache: "no-store" });
    const type = res.headers.get("content-type") || "";
    if (res.ok && type.includes("json")) {
      const raw = await res.json();
      current = { ...DEFAULT_CONFIG, ...raw };
    }
  } catch {
    /* config absente ou invalide : valeurs par défaut */
  }
  document.title = current.projectName;
  return current;
}

export const getConfig = (): AppConfig => current;

function cleanPrefix(p: string): string {
  const x = (p ?? "").trim();
  if (!x) return "";
  return "/" + x.replace(/^\/+|\/+$/g, "");
}

/** Base des requêtes HTTP : « http://hote:port/api » ou, sans URL configurée, « /api ». */
export function apiBase(): string {
  const { apiUrl, apiPort, apiPrefix } = current;
  let origin = (apiUrl || "").trim().replace(/\/+$/, "");
  if (origin && apiPort) origin += `:${apiPort}`;
  return origin + cleanPrefix(apiPrefix);
}

/** Base des WebSockets : même hôte que l'API, protocole ws(s). */
export function wsBase(): string {
  const base = apiBase();
  if (/^https?:\/\//i.test(base)) return base.replace(/^http/i, "ws");
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}${base}`;
}
