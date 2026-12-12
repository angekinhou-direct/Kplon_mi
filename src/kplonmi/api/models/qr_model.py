#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:41:39 2026

@author: hounsousamuel
"""


"""Modèles pydantic : questionnaires et réponses (anonymes)."""

from typing import Literal
from pydantic import BaseModel, Field, model_validator


# ----------------------------- Contenu JSON ------------------------------------

class QuestionItem(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=500)
    kind: Literal["rating", "choice", "text"]
    choices: list[str] | None = None        # pour kind="choice"
    required: bool = True

    @model_validator(mode="after")
    def _check_choices(self):
        if self.kind == "choice" and not (self.choices and len(self.choices) >= 2):
            raise ValueError("kind='choice' nécessite au moins 2 choices.")
        if self.kind != "choice" and self.choices:
            raise ValueError("choices n'est permis que pour kind='choice'.")
        return self


class Questionnaire(BaseModel):
    items: list[QuestionItem] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _unique_ids(self):
        ids = [i.id for i in self.items]
        if len(ids) != len(set(ids)):
            raise ValueError("Les id des questions doivent être uniques.")
        return self


class AnswerItem(BaseModel):
    id: str
    value: int | str


class Answers(BaseModel):
    answers: list[AnswerItem]


# ----------------------------- Requêtes REST -----------------------------------

class CreateQuestionData(BaseModel):
    title: str = Field(default="", max_length=200)
    questionnaire: Questionnaire
    group_id: int | None = None
    period: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")


class GetQuestionData(BaseModel):
    question_id: int


class ListQuestionsData(BaseModel):
    limit: int | None = 100
    offset: int | None = 0
    owner_id: int | None = None
    group_id: int | None = None
    is_open: bool | None = None
    period: str | None = None


class CloseQuestionData(BaseModel):
    question_id: int


class DeleteQuestionData(BaseModel):
    question_id: int


class SubmitResponseData(BaseModel):
    """Le répondant est celui du token : il sert à vérifier le droit de répondre, il n'est PAS stocké avec la réponse."""
    question_id: int
    answers: list[AnswerItem]


class HasRespondedData(BaseModel):
    question_id: int


class QuestionResultsData(BaseModel):
    question_id: int
