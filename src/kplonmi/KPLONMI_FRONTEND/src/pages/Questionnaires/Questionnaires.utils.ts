import { core } from "@/api/session";
import type { ApiEnvelope, Question, QuestionItem, QuestionResults } from "@/api/types";
import type { AnswerMap } from "./Questionnaires.types";

export const listAvailable = () => core.post<ApiEnvelope<Question[]>>("question/available");
export const listManaged = () => core.post<ApiEnvelope<Question[]>>("question/managed");
export const getQuestion = (id: number) => core.post<ApiEnvelope<Question>>("question/get", { question_id: id });
export const getResults = (id: number) => core.post<ApiEnvelope<QuestionResults>>("question/results", { question_id: id });
export const closeQuestion = (id: number) => core.post<ApiEnvelope<unknown>>("question/close", { question_id: id });
export const deleteQuestion = (id: number) => core.post<ApiEnvelope<null>>("question/delete", { question_id: id });

/** Le serveur n'enregistre aucun lien entre toi et tes réponses (anonymat). */
export function submitResponse(questionId: number, items: QuestionItem[], values: AnswerMap) {
  const answers = items
    .filter((i) => values[i.id] !== undefined && values[i.id] !== "")
    .map((i) => ({ id: i.id, value: values[i.id] as number | string }));
  return core.post<ApiEnvelope<null>>("response/submit", { question_id: questionId, answers });
}

export const missingRequired = (items: QuestionItem[], values: AnswerMap) =>
  items.filter((i) => i.required && (values[i.id] === undefined || values[i.id] === ""));

export const periodLabel = (p: string | null) =>
  p ? new Date(p + "-01T00:00:00").toLocaleDateString("fr-FR", { month: "long", year: "numeric" }) : "";

export const scopeLabel = (q: Question) => (q.group_id == null ? "Public" : q.group_name ?? `Groupe #${q.group_id}`);
