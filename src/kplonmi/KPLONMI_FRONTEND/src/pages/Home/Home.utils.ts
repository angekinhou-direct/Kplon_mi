import type { Role } from "@/api/types";
import type { Feature, QuickLink } from "./Home.types";

export const FEATURES: Feature[] = [
  { icon: "🤝", title: "Un mentor à tes côtés", text: "Un étudiant qui a déjà validé sa première année dans ta filière te guide, de l'été avant la rentrée jusqu'à la fin de l'année." },
  { icon: "👥", title: "Un petit groupe", text: "Un groupe de 5 à 7 bacheliers pour poser tes questions sans te sentir seul·e." },
  { icon: "📚", title: "Des ressources partagées", text: "Anciens cours, fiches de révision, sujets passés : tout est rangé dans le hub, par groupe ou pour tous." },
  { icon: "🕶️", title: "Anonymat respecté", text: "Seuls ton nom d'utilisateur et ta photo sont visibles. Les questionnaires de satisfaction sont réellement anonymes." },
];

export const STEPS = [
  "Crée ton compte et choisis ton mentor ou ton groupe.",
  "Rejoins la discussion de ton groupe et pose tes questions.",
  "Consulte les ressources du hub et réponds au questionnaire du mois.",
];

export function quickLinks(role: Role): QuickLink[] {
  const base: QuickLink[] = [
    { to: "/conversations", icon: "💬", label: "Conversations", hint: "Ton groupe et tes messages privés" },
    { to: "/public", icon: "📚", label: "Hub public", hint: "Ressources ouvertes à tous" },
    { to: "/questionnaires", icon: "📝", label: "Questionnaires", hint: "Donne ton avis, de façon anonyme" },
    { to: "/dashboard", icon: "📊", label: "Tableau de bord", hint: "Suivi de l'activité" },
  ];
  if (role === "admin") base.push({ to: "/admin", icon: "🛡️", label: "Espace admin", hint: "Utilisateurs, groupes, contenus" });
  if (role !== "mentoré") base.push({ to: "/questionnaires/new", icon: "➕", label: "Nouveau questionnaire", hint: "Pour ton groupe ou pour tous" });
  return base;
}
