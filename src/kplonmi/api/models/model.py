#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 07:38:40 2026

@author: hounsousamuel
"""

from enum import StrEnum
from pydantic import BaseModel, Field
from kplonmi.managers.models import (
    UsagePlan, AcountType, CommunityType,
    HubDocSource, MessageSource
)
from kplonmi.configs.config import (
    PROFILE_DIR, PUBLIC_DIR, GROUP_HUB_DIR, CONV_GROUP_DIR
)


class RefreshTokenData(BaseModel):
    token: str


class CreateAccountData(BaseModel):
    new_group_name: str | None = None   # None = j'ai choisi des groupes existants (group_id) ; sinon : créer un groupe de ce nom
    nom: str = Field(description="Nom de l'utilisateur")
    prenom: str = Field(description="Prénom de l'utilisateur.")
    username: str = Field(description="Nom d'utilisateur")
    email: str = Field(description="email de l'utilisateur")
    telephone: str = Field(description="Téléphone de l'utilisateur")
    password: str = Field(description="Mot de passe en clair", exclude=True)
    secret: str = Field(description="Mot ou phrase secrète en clair", exclude=True)
    secret_question: str | None = Field(default=None, description="Question pour aider à se souvenir de la phrase secrète.")
    secret2: str = Field(description="Deuxième mot ou phrase secrète en clair", exclude=True)
    secret_question2: str | None = Field(default=None, description="Question pour aider à se souvenir de la phrase secrète.")
    plan: UsagePlan = Field(description="Plan d'usage")
    filiere: str = Field(description="Filière")
    mentor_id: int | None = Field(default=None, description="Id du mentor (uniquement pour un mentoré)")
    acount_type: AcountType = Field(default=AcountType.MENTORE, description="Rôle : mentor ou mentoré")
    group_id: list[int] = Field(default_factory=list, exclude=True)
    
    profile_path: str | None = Field(default=None, description="Chemin du fichier profile", exclude=True)
    admin_password: str | None = Field(default=None, exclude=True)

class LoginData(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    password: str
    admin_password: str | None = None


class ResetPasswordData(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    new_password: str
    secret1: str
    secret2: str


class ResetSecret1Data(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    password: str
    new_secret1: str
    secret2: str


class ResetSecret2Data(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    password: str
    secret1: str
    new_secret2: str


class GetSecretQuestion1(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    password: str
    secret1: str


class GetSecretQuestion2(BaseModel):
    username: str
    tel_or_email: str
    is_mail: bool
    password: str
    secret2: str

class BuyPlanData(BaseModel):
    plan: UsagePlan
    account_type: AcountType

class UploadConvGroupDocs(BaseModel):
    id: int
    for_group: bool
    receiver_id: list

class UploadPublicGroupHub(BaseModel):
    public: bool
    group_id: int | None = None

class DFor_(StrEnum):
    profile_img    = "profile_img"
    conv_group_doc = "conv_group_doc"
    public_hub     = "public_hub"
    group_hub      =   "group_hub"

D_FOR_MAPPING = {
    DFor_.profile_img: PROFILE_DIR,
    DFor_.conv_group_doc: CONV_GROUP_DIR,
    DFor_.group_hub: GROUP_HUB_DIR,
    DFor_.public_hub: PUBLIC_DIR
}


class DowloadFileData(BaseModel):
    name: str
    for_: DFor_
    download: bool = False
    
    
# --- Lecture utilisateurs ---
class GetUserData(BaseModel):
    user_id: int


class ListUsersData(BaseModel):
    acount_type: AcountType | None = None
    username: str | None = None
    email: str | None = None
    filiere: str | None = None
    mentor_id: int | None = None
    limit: int = Field(ge=0, le=10000, default=100)
    offset: int = 0


# --- Lecture groupes ---
class GetGroupData(BaseModel):
    group_id: int


class ListGroupsData(BaseModel):
    mentor_id: int | None = None
    name: str | None = None
    is_community: bool | None = None
    community_type: CommunityType | None = None
    is_full: bool | None = None
    user_id: int | None = None
    limit: int = Field(ge=0, le=10000, default=100)
    offset: int = 0


class ListGroupsWithoutMentorData(BaseModel):
    include_full: bool = False
    limit: int = 100
    offset: int = 0


class ListAvailableMentorsData(BaseModel):
    pass


# --- Création groupe ---
class CreateGroupData(BaseModel):
    name: str
    is_community: bool = False
    community_type: CommunityType | None = None
    mentor_id: int | None = None
    mentores_id: list[int] | None = None


# --- Conversations ---
class GetConversationData(BaseModel):
    conv_id: int


class ListConversationsData(BaseModel):
    sender_id: int | None = None
    receiver_id: int | None = None
    limit: int = 100
    offset: int = 0


class CreateConversationData(BaseModel):
    receiver_id: int


# --- Messages ---
class GetMessageData(BaseModel):
    message_id: int


class ListMessagesData(BaseModel):
    conversation_id: int | None = None
    group_id: int | None = None
    sender_id: int | None = None
    source: MessageSource | None = None
    is_file_only: bool = False
    after_id: int | None = None   # rattrapage : seulement les messages d'id > after_id
    limit: int = 100
    offset: int = 0


# --- Hub docs ---
class GetHubDocData(BaseModel):
    hub_id: int


class ListHubDocsData(BaseModel):
    group_id: int | None = None
    sender_id: int | None = None
    source: HubDocSource | None = None
    limit: int = 100
    offset: int = 0


class CreateHubDocData(BaseModel):
    path: str
    source: HubDocSource
    group_id: int | None = None


# --- Group management ---
class AddToGroupData(BaseModel):
    group_id: int
    user_ids: list[int]


class RemoveFromGroupData(BaseModel):
    group_id: int
    user_ids: list[int]
    delete_if_empty: bool = True


class MoveUserData(BaseModel):
    user_id: int
    from_id: int
    to_id: int
    delete_source_if_empty: bool = True


class AddMentorData(BaseModel):
    group_id: int
    mentor_id: int
    replace_mentor: bool = False