#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validation des réponses et agrégation anonyme des résultats."""

import json
from kplonmi.configs.config import MAX_ANSWER_TEXT_LEN
from kplonmi.managers.db_errors import InvalidResponseError, InvalidQuestionError
from kplonmi.api.models.qr_model import Questionnaire, AnswerItem

RATING_MIN, RATING_MAX = 1, 5


def parse_questionnaire(raw: str) -> Questionnaire:
    try:
        return Questionnaire.model_validate(json.loads(raw))
    except Exception as e:
        raise InvalidQuestionError("Contenu de questionnaire invalide.") from e


def validate_answers(questionnaire: Questionnaire, answers: list[AnswerItem]) -> dict:
    """Vérifie les réponses contre le questionnaire. Retourne {id_question: valeur}."""
    by_id = {i.id: i for i in questionnaire.items}
    given: dict = {}
    for a in answers:
        item = by_id.get(a.id)
        if item is None:
            raise InvalidResponseError(f"Question inconnue : {a.id!r}.")
        if a.id in given:
            raise InvalidResponseError(f"Question répondue deux fois : {a.id!r}.")
        v = a.value
        if item.kind == "rating":
            if isinstance(v, bool) or not isinstance(v, int) or not RATING_MIN <= v <= RATING_MAX:
                raise InvalidResponseError(f"{a.id!r} : note attendue entre {RATING_MIN} et {RATING_MAX}.")
        elif item.kind == "choice":
            if v not in (item.choices or []):
                raise InvalidResponseError(f"{a.id!r} : choix invalide.")
        else:
            if not isinstance(v, str) or len(v) > MAX_ANSWER_TEXT_LEN:
                raise InvalidResponseError(
                    f"{a.id!r} : texte attendu (max {MAX_ANSWER_TEXT_LEN} caractères)."
                )
            v = v.strip()
        given[a.id] = v
    missing = [i.id for i in questionnaire.items if i.required and i.id not in given]
    if missing:
        raise InvalidResponseError(f"Questions obligatoires sans réponse : {missing}.")
    return given


def aggregate(questionnaire: Questionnaire, raw_responses: list[str]) -> dict:
    """Résultats agrégés (moyennes, comptages, commentaires libres). Aucune identité."""
    parsed = []
    for raw in raw_responses:
        try:
            parsed.append(json.loads(raw).get("answers", {}))
        except Exception:
            continue
    out = []
    for item in questionnaire.items:
        values = [p[item.id] for p in parsed if item.id in p]
        entry = {"id": item.id, "text": item.text, "kind": item.kind, "n": len(values)}
        if item.kind == "rating":
            entry["average"] = round(sum(values) / len(values), 2) if values else None
            entry["distribution"] = {str(k): values.count(k) for k in range(RATING_MIN, RATING_MAX + 1)}
        elif item.kind == "choice":
            entry["counts"] = {c: values.count(c) for c in (item.choices or [])}
        else:
            entry["comments"] = [v for v in values if v]      # ordre déjà aléatoire (DB)
        out.append(entry)
    return {"n_responses": len(parsed), "items": out}
