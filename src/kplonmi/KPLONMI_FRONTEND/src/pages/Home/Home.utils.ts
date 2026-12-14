import type { Role } from "@/api/types";
import type { Feature, QuickLink } from "./Home.types";

export const FEATURES: Feature[] = [
  { title: "Un mentor dans ta filière", text: "Un étudiant qui a déjà validé sa première année te guide, de l'été avant la rentrée jusqu'à la fin de l'année." },
  { title: "Un groupe de 5 à 7 bacheliers", text: "Pour poser tes questions sans te sentir seul·e, et voir que les autres se les posent aussi." },
  { title: "Un hub de ressources", text: "Anciens cours, fiches de révision, sujets passés : tout est rangé par groupe, ou ouvert à tous." },
  { title: "Ton identité protégée", text: "Seuls ton nom d'utilisateur et ta photo sont visibles. Les questionnaires de satisfaction sont réellement anonymes." },
];

export const STEPS = [
  "Crée ton compte, puis choisis ton mentor ou ton groupe.",
  "Rejoins la discussion de ton groupe et pose tes questions.",
  "Consulte les ressources du hub et réponds au questionnaire du mois.",
];

export function quickLinks(role: Role): QuickLink[] {
  const base: QuickLink[] = [
    { to: "/conversations", label: "Conversations", hint: "Ton groupe et tes messages privés" },
    { to: "/public", label: "Hub public", hint: "Ressources ouvertes à tous" },
    { to: "/questionnaires", label: "Questionnaires", hint: "Donne ton avis, de façon anonyme" },
    { to: "/dashboard", label: "Tableau de bord", hint: "Suivi de l'activité" },
  ];
  if (role === "admin") base.push({ to: "/admin", label: "Espace admin", hint: "Utilisateurs, groupes, contenus" });
  if (role !== "mentoré") base.push({ to: "/questionnaires/new", label: "Nouveau questionnaire", hint: "Pour ton groupe ou pour tous" });
  return base;
}
