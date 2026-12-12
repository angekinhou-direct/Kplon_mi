import type { QuestionItem } from "@/api/types";

export type QTab = "todo" | "done" | "managed";
export type AnswerValue = number | string;
export type AnswerMap = Record<string, AnswerValue | undefined>;
export type { QuestionItem };
