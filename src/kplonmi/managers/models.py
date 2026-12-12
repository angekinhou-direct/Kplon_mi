#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Oct 27 09:06:17 2026

@author: hounsousamuel
"""

import json
from enum import StrEnum
from typing import List, Optional
from datetime import datetime
from sqlalchemy import Index, text
from sqlmodel import SQLModel, Field, Relationship
from kplonmi.utils.datetime_utils import utcnow


class AcountType(StrEnum):
    MENTOR  = "mentor"
    MENTORE = "mentoré"
    ADMIN   = "admin"


class UsagePlan(StrEnum):
    FREE      = "free"
    STANDARD  = "standard"
    PREMIUM  = "premium"


class MessageSource(StrEnum):
    GROUP = "group"
    USER  = "user"

class CommunityType(StrEnum):
    MENTORS   = "mentors"
    MENTORES  = "mentores"
    OPEN      = "open"
    
class KplonmiUser(SQLModel, table=True):
    __tablename__ = "kplonmi_user"
    __table_args__ = (
        # Un seul admin, garanti par la base (plus de course entre deux créations)
        Index(
            "ux_kplonmi_user_one_admin", "acount_type", unique=True,
            sqlite_where=text("acount_type = 'ADMIN'"),
        ),
        {"extend_existing": True},
    )

    id: int | None = Field(primary_key=True, default=None)
    acount_type: AcountType = Field(index=True, description="Rôle : admin, mentor ou mentoré")

    nom: str = Field(description="Nom de l'utilisateur")
    prenom: str = Field(description="Prénom de l'utilisateur.")
    username: str = Field(description="Nom d'utilisateur", unique=True)
    email: str = Field(description="email de l'utilisateur", unique=True)
    telephone: str = Field(description="Téléphone de l'utilisateur", unique=True)
    profile_path: str | None = Field(default=None, description="Chemin du fichier profile")
    password_hash: str | None = Field(default=None, description="Hash du mot de passe", exclude=True)
    secret_hash: str | None = Field(default=None, description="Hash du mot ou phrase secrète", exclude=True)
    secret_question: str | None = Field(default=None, description="Question pour aider à se souvenir de la phrase secrète.")
    secret_hash2: str | None = Field(default=None, description="Hash du mot ou phrase secrète", exclude=True)
    secret_question2: str | None = Field(default=None, description="Question pour aider à se souvenir de la phrase secrète.")
    plan: UsagePlan | None = Field(description="Plan d'usage, optionel pour 'admin'", default=None)
    filiere: str = Field(description="Filière")
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")

    # Lien mentoré -> mentor (même table, relation « liste d'adjacence »)
    is_deleted: bool = Field(default=False, index=True, description="Compte supprimé (anonymisé, ligne conservée)")
    mentor_id: int | None = Field(default=None, foreign_key="kplonmi_user.id", index=True)
    mentor: Optional["KplonmiUser"] = Relationship(
        back_populates="mentores",
        sa_relationship_kwargs={
            "remote_side": "KplonmiUser.id",   # le côté « parent » est celui qui porte l'id
            "lazy": "selectin",
            "join_depth": 1,   # Sans ça relation vers une mm table echoue (selectin marche pas), s'arrêter a un niveau de récurtion pour eviter récursion infinie
        },
    )
    mentores: List["KplonmiUser"] = Relationship(
        back_populates="mentor",
        sa_relationship_kwargs={
            "lazy": "selectin",
            "join_depth": 1,
            "order_by": "KplonmiUser.id",
        },
    )
    hubs: List["HubDoc"] = Relationship(
        back_populates="sender",
        sa_relationship_kwargs={
            "lazy": "selectin",
            "order_by": "HubDoc.id",
            "cascade": "all, delete-orphan",
        }
    )
    
    def is_admin(self):
        return self.acount_type == AcountType.ADMIN


class Message(SQLModel, table=True):
    __tablename__ = "message"
    __table_args__ = {"extend_existing": True}

    id: int | None = Field(primary_key=True, default=None)
    content: str = Field(description="Contenu du message", default_factory=str)
    source: MessageSource = Field(description="Source du message (group/user)")
    is_file: bool = Field(description="Indique si c'est un fichier", default=False)
    path: str | None = Field(default=None, description="Chemin du fichier (si is_file=True)")
    sender_id: int | None = Field(description="Id du sender", default=None, foreign_key="kplonmi_user.id")
    receiver_id: str  = Field(description="Id du receveur(s)", default_factory=lambda: json.dumps([]))
    conversation_id: int | None = Field(
        default=None,
        description="Id de la source(conversation), optionnel",
        foreign_key="conversation.id",
    )
    group_id: int | None = Field(
        default=None,
        description="Id de la source(group), optionnel",
        foreign_key="group.id",
    )
    conversation: Optional["Conversation"] = Relationship(
        back_populates="messages",
        sa_relationship_kwargs={"lazy": "selectin"}
    )
    group: Optional["Group"] = Relationship(
        back_populates="messages",
        sa_relationship_kwargs={"lazy": "selectin"}
    )
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")


class Conversation(SQLModel, table=True):
    __tablename__ = "conversation"
    __table_args__ = {"extend_existing": True}

    id: int | None = Field(primary_key=True, default=None)
    messages: List["Message"] = Relationship(
        back_populates="conversation",
        sa_relationship_kwargs={
            "lazy": "select",
            "order_by": "Message.id",
            "cascade": "all, delete-orphan",
        } # Chargement a l'accès, je vais pas utiliser pour eviter de charger tout les messages d'un coup, a revoir quand même
    )
    sender_id: int = Field(description="User 1 (le premier a envoyé de message), de la conversation", foreign_key="kplonmi_user.id")
    receiver_id: int = Field(description="User 2 de la conversation", foreign_key="kplonmi_user.id")
    sender_left: bool = Field(default=False, description="Le sender a quitté la conversation")
    receiver_left: bool = Field(default=False, description="Le receiver a quitté la conversation")

    # user_id: str = Field(description="Optionel, id de la conversation, json sérialisé", default_factory=lambda: json.dumps(""))   # Json sérialisé
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")


class Group(SQLModel, table=True):
    __tablename__ = "group"
    __table_args__ = {"extend_existing": True}

    id: int | None = Field(primary_key=True, default=None)
    name: str = Field(default_factory=str, description="Nom du groupe")
    is_community: bool = Field(default=False, description="Groupe communautaire (ouvert à tous) ou non")
    community_type: CommunityType | None = Field(default=None, description="Indique le type de communauté")
    is_full: bool = Field(default=False, description="Indique si le groupe est plein")
    n_member: int = Field(default=0, description="Nombre de membres actuels")
    mentor_id: int | None = Field(default=None, description="Id du mentor du groupe (optionnel)", foreign_key="kplonmi_user.id")
    mentores_id: str = Field(
        default_factory=lambda: json.dumps([]),
        description="Optionel, id des membres du groupe(or mentor), json sérialisé",
    )
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")
    
    messages: List["Message"] = Relationship(
        back_populates="group",
        sa_relationship_kwargs={
            "lazy": "select",
            "order_by": "Message.id",
            "cascade": "all, delete-orphan",
        }  # Pareil
    )
    hub_docs: List["HubDoc"] = Relationship(
        back_populates="group",
        sa_relationship_kwargs={
            "lazy": "selectin",
            "order_by": "HubDoc.id",
            "cascade": "all, delete-orphan",
        }
    )
    
    
class Questions(SQLModel, table=True):
    """Questionnaire (ex : satisfaction mensuelle d'un groupe).

    `content` = JSON du questionnaire (voir api/models/qr_model.py).
    `group_id` = groupe dont les membres peuvent répondre (None = pas de groupe cible).
    """
    __tablename__ = "question"
    __table_args__ = {"extend_existing": True}

    id: int | None = Field(primary_key=True, default=None)
    title: str = Field(default_factory=str, description="Titre du questionnaire")
    content: str = Field(description="Contenu json sérialisé du questionnaire")
    owner_id: int = Field(description="Id du proprio", foreign_key="kplonmi_user.id")
    group_id: int | None = Field(
        default=None, foreign_key="group.id",
        description="Groupe dont les membres répondent (optionnel)",
    )
    period: str | None = Field(default=None, description="Période, ex : 2026-11 (questionnaire mensuel)")
    is_open: bool = Field(default=True, description="False = clos, plus de réponses acceptées")
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")

    # lazy="select" : on ne charge jamais les réponses d'un coup
    responses: List["Responses"] = Relationship(
        back_populates="question",
        sa_relationship_kwargs={"lazy": "select", "cascade": "all, delete-orphan"},
    )
    participants: List["QuestionParticipant"] = Relationship(
        sa_relationship_kwargs={"lazy": "select", "cascade": "all, delete-orphan"},
    )


class Responses(SQLModel, table=True):
    """Réponse ANONYME : aucun lien vers l'utilisateur, aucune date précise.

    Qui a répondu est noté à part (QuestionParticipant), sans lien avec cette ligne.
    """
    __tablename__ = "reponse"
    __table_args__ = {"extend_existing": True}

    id: int | None = Field(primary_key=True, default=None)
    content: str = Field(description="Contenu json sérialisé de la réponse")
    question_id: int | None = Field(
        default=None,
        description="id du questionnaire associé",
        foreign_key="question.id",
    )
    period: str | None = Field(default=None, description="Période (mois) : pas d'horodatage précis, par anonymat")
    question: Optional["Questions"] = Relationship(
        back_populates="responses",
        sa_relationship_kwargs={"lazy": "selectin"}
    )


class QuestionParticipant(SQLModel, table=True):
    """« Cet utilisateur a déjà répondu » (évite le double vote).

    Table SANS rowid et SANS date : l'ordre d'insertion n'est pas conservé,
    donc impossible de rapprocher une ligne d'ici d'une ligne de `reponse`.
    """
    __tablename__ = "question_participant"
    __table_args__ = {"extend_existing": True, "sqlite_with_rowid": False}

    question_id: int = Field(foreign_key="question.id", primary_key=True)
    user_id: int = Field(foreign_key="kplonmi_user.id", primary_key=True)


class HubDocSource(StrEnum):
    GROUP   = "group"
    PUBLIC  = "public"


class HubDoc(SQLModel, table=True):
    __tablename__ = "hub_docs"
    __table_args__ = {"extend_existing": True}
    
    id: int | None = Field(primary_key=True, default=None)
    path: str | None = Field(default=None, description="Nom du fichier")
    source: HubDocSource = Field(description="Source, group/public")
    sender_id: int = Field(description="Id de l'envoyeur", foreign_key="kplonmi_user.id")
    group_id: int | None = Field(
        default=None,
        description="Id de la source(group), optionnel",
        foreign_key="group.id",
    )
    created_at: datetime = Field(default_factory=utcnow, description="Date de création.")
    updated_at: datetime = Field(default_factory=utcnow, description="Date de dernière modifications !")
    sender: Optional[KplonmiUser] = Relationship(
        back_populates="hubs",
        sa_relationship_kwargs={
            "lazy": "selectin",
        }
    )
    group: Optional[Group] = Relationship(
        back_populates="hub_docs",
        sa_relationship_kwargs={
            "lazy": "selectin",
        }
    )