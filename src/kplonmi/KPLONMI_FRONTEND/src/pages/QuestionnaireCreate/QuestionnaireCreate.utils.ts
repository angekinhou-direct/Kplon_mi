import { core } from "@/api/session";
import type { ApiEnvelope, Group, Question, User } from "@/api/types";
import type { DraftItem, Target } from "./QuestionnaireCreate.types";

let uid = 0;
export const newItem = (kind: DraftItem["kind"] = "rating", text = ""): DraftItem => ({ uid: ++uid, text, kind, choicesText: "", required: true });

/** Modèle du cahier des charges : satisfaction mensuelle. */
export const monthlyTemplate = (): DraftItem[] => [
  newItem("rating", "Je me sens bien accompagné·e par mon mentor."),
  newItem("rating", "Les échanges dans mon groupe m'aident."),
  { ...newItem("choice", "À quelle fréquence échanges-tu avec ton groupe ?"), choicesText: "Tous les jours\nChaque semaine\nRarement" },
  { ...newItem("text", "Que pourrait-on améliorer ?"), required: false },
];

export const currentPeriod = () => new Date().toISOString().slice(0, 7);

export const listMyGroups = () => core.post<ApiEnvelope<Group[]>>("group/mine");

/** Mentor : uniquement son groupe. Admin : le public et tous les groupes de mentorat. */
export function targetsFor(user: User, groups: Group[]): Target[] {
  const list = groups.filter((g) => !g.is_community && (user.acount_type === "admin" || g.mentor_id === user.id));
  const t = list.map((g) => ({ value: String(g.id), label: g.name }));
  return user.acount_type === "admin" ? [{ value: "public", label: "🌍 Public (tout le monde)" }, ...t] : t;
}

export function validateDraft(title: string, items: DraftItem[]): string | null {
  if (!title.trim()) return "Donne un titre au questionnaire.";
  if (!items.length) return "Ajoute au moins une question.";
  for (const [i, it] of items.entries()) {
    if (!it.text.trim()) return `La question ${i + 1} est vide.`;
    if (it.kind === "choice" && splitChoices(it.choicesText).length < 2) return `La question ${i + 1} doit avoir au moins 2 choix.`;
  }
  return null;
}

export const splitChoices = (t: string) => [...new Set(t.split("\n").map((s) => s.trim()).filter(Boolean))];

export function createQuestionnaire(title: string, items: DraftItem[], target: string, period: string) {
  return core.post<ApiEnvelope<Question>>("question/create", {
    title: title.trim(),
    group_id: target === "public" ? null : Number(target),
    period: period || null,
    questionnaire: {
      items: items.map((it, i) => ({
        id: `q${i + 1}`, text: it.text.trim(), kind: it.kind, required: it.required,
        choices: it.kind === "choice" ? splitChoices(it.choicesText) : null,
      })),
    },
  });
}
