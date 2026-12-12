import { getConfig } from "@/config/config";
import { getApiStatus } from "../Signup/Signup.utils";
import type { SetupState } from "./AdminSetup.types";

/** La page n'est utilisable que si config.json l'autorise ET qu'aucun admin n'existe encore. */
export async function checkSetup(): Promise<SetupState> {
  if (!getConfig().allowAdminSignup) return "disabled";
  try {
    const r = await getApiStatus();
    return r.data.admin_exists ? "exists" : "ready";
  } catch {
    return "disabled";
  }
}
