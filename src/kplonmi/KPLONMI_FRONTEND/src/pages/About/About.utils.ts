import type { AboutFact } from "./About.types";

export const VERSION = "1.0.0";

export function facts(projectName: string): AboutFact[] {
  return [
    { label: "Application", value: projectName },
    { label: "Version du front", value: VERSION },
    { label: "Public", value: "Nouveaux bacheliers et mentors (étudiants de 2e année)" },
    { label: "Premier terrain", value: "Pilote gratuit à l'IFRI, Cotonou (Bénin)" },
  ];
}
