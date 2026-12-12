#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""

"""
Erreurs nommées de la couche base de données.

Idée : les routes (et les websockets) font `except DBError as e` puis lisent
`e.code` (nom de la classe) et `str(e)` (message en français) pour répondre
précisément, au lieu d'attraper un ValueError / TypeError générique.

Compatibilité : les erreurs de validation héritent AUSSI de ValueError et les
erreurs de type de TypeError, donc les anciens `except ValueError` marchent encore.
"""


class DBError(Exception):
    """Racine de toutes les erreurs de la couche DB."""

    user_message = "Erreur de base de données."

    def __init__(self, message: str | None = None, **context):
        super().__init__(message or self.user_message)
        self.context = context

    @property
    def code(self) -> str:
        return type(self).__name__


# ---------------------------------------------------------------------------
# Conflits d'unicité / d'état
# ---------------------------------------------------------------------------

class AdminAlreadyExists(DBError):
    user_message = "Un administrateur existe déjà : un seul compte admin est autorisé."


class DuplicateObject(DBError):
    """Violation d'unicité (username, email, telephone, ...). `context['field']` = colonne."""
    user_message = "Cette valeur est déjà utilisée."


class StateConflictError(DBError):
    """L'opération est impossible dans l'état actuel des données."""
    user_message = "Opération impossible dans l'état actuel."


class MentorGroupLimitError(StateConflictError):
    user_message = "Ce mentor a déjà atteint son nombre maximum de groupes."


class GroupFullError(StateConflictError):
    user_message = "Ce groupe est complet."


class QuestionClosedError(StateConflictError):
    user_message = "Ce questionnaire est clos."


class ConversationClosedError(StateConflictError):
    user_message = "Cette conversation est fermée : l'autre personne l'a quittée."


class AlreadyRespondedError(StateConflictError):
    user_message = "Vous avez déjà répondu à ce questionnaire."


class NotEnoughResponsesError(StateConflictError):
    user_message = "Pas assez de réponses pour afficher des résultats anonymes."


class ObjectInUseError(StateConflictError):
    """Suppression refusée : d'autres lignes pointent encore vers cet objet (clé étrangère)."""
    user_message = "Suppression impossible : cet élément est encore utilisé."


class PersistenceError(DBError):
    """L'écriture en base a échoué (ligne non enregistrée)."""
    user_message = "Enregistrement impossible."


# ---------------------------------------------------------------------------
# Introuvable / accès refusé
# ---------------------------------------------------------------------------

class NotFoundError(DBError):
    user_message = "Ressource introuvable."


class UserNotFoundError(NotFoundError):
    user_message = "Utilisateur introuvable."


class GroupNotFoundError(NotFoundError):
    user_message = "Groupe introuvable."


class ConversationNotFoundError(NotFoundError):
    user_message = "Conversation introuvable."


class MessageNotFoundError(NotFoundError):
    user_message = "Message introuvable."


class HubDocNotFoundError(NotFoundError):
    user_message = "Document introuvable."


class QuestionNotFoundError(NotFoundError):
    user_message = "Questionnaire introuvable."


class AccessDeniedError(DBError):
    user_message = "Accès refusé."


class AdminOnlyError(AccessDeniedError):
    user_message = "Seul l'administrateur peut effectuer cette action."


class NotOwnerError(AccessDeniedError):
    user_message = "Seul le propriétaire (ou l'administrateur) peut effectuer cette action."


class GroupManagerOnlyError(AccessDeniedError):
    user_message = "Seul l'administrateur ou le mentor du groupe peut faire cela."


class AdminProtectedError(AccessDeniedError):
    user_message = "Le compte administrateur ne peut pas être supprimé."


class NotInConversationError(AccessDeniedError):
    user_message = "Vous ne faites pas partie de cette conversation."


class NotInGroupError(AccessDeniedError):
    user_message = "Vous n'avez pas accès à ce groupe."


# ---------------------------------------------------------------------------
# Validation (hérite aussi de ValueError, pour ne rien casser)
# ---------------------------------------------------------------------------

class DBValidationError(DBError, ValueError):
    user_message = "Données invalides."


class EmptyKwargsError(DBValidationError):
    user_message = "Aucune donnée fournie."


class MissingFieldError(DBValidationError):
    user_message = "Un champ obligatoire est manquant."


class UnknownFieldError(DBValidationError):
    user_message = "Un champ fourni n'existe pas."


class InvalidFieldTypeError(DBValidationError):
    user_message = "Un champ a un type invalide."


class ImmutableFieldError(DBValidationError):
    user_message = "Ce champ ne peut pas être modifié."


class MentorNotFoundError(DBValidationError):
    user_message = "Le mentor indiqué n'existe pas."


class MentorLinkNotAllowedError(DBValidationError):
    user_message = "Seul un mentoré peut avoir un mentor."


class ConstraintViolationError(DBValidationError):
    """Une contrainte de la base n'est pas respectée (NOT NULL, CHECK, ...)."""
    user_message = "Une contrainte de la base de données n'est pas respectée."


class InvalidReferenceError(ConstraintViolationError):
    """Clé étrangère : la ligne référencée n'existe pas (conversation, groupe, utilisateur...)."""
    user_message = "Une référence est invalide : l'élément lié n'existe pas."


class InvalidMessageError(DBValidationError):
    user_message = "Message invalide."


class InvalidGroupError(DBValidationError):
    user_message = "Groupe invalide."


class GroupCapacityError(InvalidGroupError):
    user_message = "Le nombre de membres dépasse la capacité d'un groupe."


class InvalidConversationError(DBValidationError):
    user_message = "Conversation invalide."


class InvalidHubDocError(DBValidationError):
    user_message = "Document invalide."


class InvalidQuestionError(DBValidationError):
    user_message = "Questionnaire invalide."


class InvalidResponseError(DBValidationError):
    user_message = "Réponse invalide."


# ---------------------------------------------------------------------------
# Type d'argument (hérite aussi de TypeError)
# ---------------------------------------------------------------------------

class InvalidArgumentTypeError(DBError, TypeError):
    """Un paramètre n'a pas le bon type. context: param, expected, got."""
    user_message = "Un paramètre a un type invalide."


__all__ = [n for n, v in list(globals().items())
           if isinstance(v, type) and issubclass(v, Exception)]
