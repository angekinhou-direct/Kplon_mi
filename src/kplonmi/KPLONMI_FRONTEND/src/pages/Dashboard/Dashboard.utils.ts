import { core } from "@/api/session";
import type { ApiEnvelope } from "@/api/types";
import type { DashData } from "./Dashboard.types";

export const loadDashboard = () => core.post<ApiEnvelope<DashData>>("dashboard/me");

export const satisfactionTone = (avg: number) => (avg >= 4 ? "success" : avg >= 3 ? "warning" : "danger") as "success" | "warning" | "danger";
