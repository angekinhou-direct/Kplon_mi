import type { QuestionKind } from "@/api/types";

export interface DraftItem {
  uid: number;
  text: string;
  kind: QuestionKind;
  choicesText: string; // une proposition par ligne
  required: boolean;
}

export interface Target {
  value: string; // "public" ou l'id du groupe
  label: string;
}
