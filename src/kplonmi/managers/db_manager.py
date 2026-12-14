#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Oct 27 09:06:20 2026

@author: hounsousamuel
"""

import os
import re
import json
import random
import operator
from datetime import datetime
from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel, select, or_, func, and_
from sqlalchemy import update as sa_update, delete as sa_delete
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from contextlib import asynccontextmanager
from typing import get_origin
from kplonmi.utils.loop_utils import _run_async
from kplonmi.utils.datetime_utils import utcnow
from kplonmi.managers.models import (
    KplonmiUser, AcountType, MessageSource,
    Conversation, Group, UsagePlan, Message,
    HubDoc, HubDocSource, CommunityType,
    Questions, Responses, QuestionParticipant,
)
from kplonmi.utils.annotations_accept import _annotation_accepts
from kplonmi.configs.config import MAX_GROUP, MAX_GROUPS_PER_MENTOR, DEFAULT_PROFILE, GROUP_NAME_MAX, MIN_GROUP_SIZE
from kplonmi.managers.db_errors import (  # noqa: F401  (réexportées pour les routes)
    DBError, AdminAlreadyExists, DuplicateObject, EmptyKwargsError,
    MissingFieldError, UnknownFieldError, InvalidFieldTypeError, ImmutableFieldError,
    MentorNotFoundError, MentorLinkNotAllowedError, InvalidMessageError,
    InvalidGroupError, GroupCapacityError, InvalidConversationError,
    InvalidHubDocError, InvalidArgumentTypeError,
    ConstraintViolationError, InvalidReferenceError, ObjectInUseError,
    UserNotFoundError, GroupNotFoundError, ConversationNotFoundError,
    NotInConversationError, NotInGroupError,
    AdminOnlyError, NotOwnerError, AdminProtectedError, ConversationClosedError, GroupManagerOnlyError,
    HubDocNotFoundError,
    MentorGroupLimitError, GroupFullError,
    StateConflictError, PersistenceError, QuestionNotFoundError,
    InvalidQuestionError, InvalidResponseError, QuestionClosedError,
    AlreadyRespondedError,
)
from kplonmi.utils.db_utils import _configure_sqlite_pragmas

USER = KplonmiUser

_USER_TYPES = {
    "admin": AcountType.ADMIN,
    "mentor": AcountType.MENTOR,
    "mentore": AcountType.MENTORE,
}

# Champs jamais modifiables via _update_object
_IMMUTABLE_FIELDS = frozenset({"id", "created_at", "updated_at", "acount_type"})

_OPS = {
    "eq": operator.eq, "ge": operator.ge, "gt": operator.gt,
    "le": operator.le, "lt": operator.lt,
}

# Communautés qui doivent toujours exister (créées au démarrage de l'API si absentes).
DEFAULT_COMMUNITIES = (
    ("Salon des Mentors", CommunityType.MENTORS),
    ("Espace Mentorés", CommunityType.MENTORES),
)

# Qui a accès à quelle communauté. L'admin a accès à toutes.
_COMMUNITY_ROLES = {
    CommunityType.MENTORS:  {AcountType.MENTOR},
    CommunityType.MENTORES: {AcountType.MENTORE},
    CommunityType.OPEN:     {AcountType.MENTOR, AcountType.MENTORE},
}

# Sentinel : distingue « paramètre non fourni » (pas de filtre)
# de « valeur explicite None » (filtre IS NULL).
_UNSET = object()


def _is_unique_violation(e: IntegrityError) -> bool:
    return "unique" in str(e.orig).lower()


def _is_fk_violation(e: IntegrityError) -> bool:
    return "foreign key" in str(e.orig).lower()


def _integrity_error(e: IntegrityError, model: str, deleting: bool = False) -> DBError:
    """Traduit une IntegrityError SQLAlchemy en erreur nommée (jamais de SQL brut dans le message)."""
    if _is_unique_violation(e):
        field = _unique_field(e)
        return DuplicateObject(
            f"{model} : valeur déjà utilisée ({field}).", field=field, model=model,
        )
    if _is_fk_violation(e):
        if deleting:
            return ObjectInUseError(
                f"{model} : suppression impossible, d'autres éléments en dépendent.",
                model=model,
            )
        return InvalidReferenceError(
            f"{model} : une référence pointe vers un élément inexistant "
            f"(conversation, groupe, utilisateur...).",
            model=model,
        )
    m = re.search(r"failed:\s*\w+\.(\w+)", str(e.orig))
    field = m.group(1) if m else None
    return ConstraintViolationError(
        f"{model} : contrainte non respectée" + (f" ({field})." if field else "."),
        model=model, field=field,
    )


def _unique_field(e: IntegrityError) -> str | None:
    """'UNIQUE constraint failed: kplonmi_user.username' -> 'username'."""
    m = re.search(r"failed:\s*\w+\.(\w+)", str(e.orig))
    return m.group(1) if m else None


# =============================================================================
# Helpers de construction de requêtes
# =============================================================================

def _apply_eq(stmt, *pairs):
    """Égalités optionnelles à trois états.

    - valeur is _UNSET → pas de filtre
    - valeur is None   → `colonne IS NULL`
    - autre            → `colonne == valeur`
    """
    for column, value in pairs:
        if value is _UNSET:
            continue
        if value is None:
            stmt = stmt.where(column.is_(None))
        else:
            stmt = stmt.where(column == value)
    return stmt


def _apply_in_int(stmt, column, values):
    """`column IN (values)` quand values est une liste d'ints non vide."""
    if values and all(isinstance(v, int) for v in values):
        stmt = stmt.where(or_(*[column == v for v in values]))
    return stmt


def _json_list_has(column, value: int):
    """Condition « l'entier `value` est un élément de la liste JSON stockée dans `column` ».

    Compare sans espaces sur des bornes exactes : 1 ne correspond plus à 11 ou 21.
    """
    norm = func.replace(column, " ", "")
    return or_(
        norm == f"[{value}]",
        norm.like(f"[{value},%"),
        norm.like(f"%,{value},%"),
        norm.like(f"%,{value}]"),
    )


def _apply_contains_any(stmt, column, values):
    """Au moins un des `values` est élément de la liste JSON sérialisée `column`."""
    if values and all(isinstance(v, int) for v in values):
        stmt = stmt.where(or_(*[_json_list_has(column, v) for v in values]))
    return stmt


def _apply_date(stmt, column, value, mean):
    """Comparaison de date à trois états (_UNSET / None / datetime)."""
    if value is _UNSET:
        return stmt
    if value is None:
        return stmt.where(column.is_(None))
    op = _OPS.get(mean, operator.eq)
    return stmt.where(op(column, value))


def _expect_type(param: str, value, expected: type):
    """Valide le type d'un filtre optionnel (_UNSET et None sont acceptés)."""
    if value is _UNSET or value is None:
        return
    if not isinstance(value, expected):
        raise InvalidArgumentTypeError(
            f"{param} doit être de type {expected.__name__}, reçu {type(value).__name__}.",
            param=param, expected=expected.__name__, got=type(value).__name__,
        )


def _apply_pagination(stmt, offset, limit):
    if offset is not None:
        stmt = stmt.offset(int(offset))
    if limit is not None:
        stmt = stmt.limit(int(limit))
    return stmt


class DBManager:
    def __init__(self, db_url: str):
        self.db_url = db_url
        db_path = db_url.removeprefix("sqlite+aiosqlite:///")
        if db_path and db_path != ":memory:":
            dirname = os.path.dirname(db_path)
            if dirname:
                os.makedirs(dirname, exist_ok=True)
        self._initialized = False
        _run_async(self.init_db)

    async def init_db(self):
        if self._initialized:
            return
        self.engine = create_async_engine(self.db_url)
        if "sqlite" in self.db_url:
            _configure_sqlite_pragmas(self.engine)
        async with self.engine.begin() as conn:
            await conn.run_sync(SQLModel.metadata.create_all)
        self._initialized = True

    @asynccontextmanager
    async def get_session(self):
        async with AsyncSession(self.engine, expire_on_commit=False) as session:
            yield session

    @asynccontextmanager
    async def _use_session(self, session=None):
        """Réutilise une session fournie (sans la fermer) ou en crée une jetable."""
        if session is not None:
            yield session
        else:
            async with self.get_session() as s:
                yield s

    # =============================================================================
    # Validation générique
    # =============================================================================

    @staticmethod
    def validate_model_kwargs(
        model_class: type[SQLModel], kwargs: dict, partial: bool = False
    ):
        if not issubclass(model_class, SQLModel):
            raise InvalidArgumentTypeError(
                "model_class doit être une classe de SQLModel ou Pydantic, "
                f"ou qui hérite de SQLModel. Reçu: {model_class!r}.",
                param="model_class",
            )
        model_info = dict(model_class.model_fields)
        if not model_info:
            return {}

        if not partial:
            for k, v in model_info.items():
                if v.is_required() and k not in kwargs:
                    raise MissingFieldError(
                        f"Le champ obligatoire '{k}' est manquant "
                        f"pour la classe {model_class.__name__}.",
                        field=k, model=model_class.__name__,
                    )

        valid_kwargs = {}
        for k, v in kwargs.items():
            if k not in model_info:
                raise UnknownFieldError(
                    f"Le champ '{k}' n'existe pas dans {model_class.__name__}.",
                    field=k, model=model_class.__name__,
                )
            if not _annotation_accepts(model_info[k].annotation, v):
                raise InvalidFieldTypeError(
                    f"Type invalide pour le champ '{k}' : "
                    f"attendu {get_origin(model_info[k].annotation) or model_info[k].annotation}, "
                    f"reçu {type(v).__name__}.",
                    field=k, model=model_class.__name__,
                )
            valid_kwargs[k] = v

        return valid_kwargs

    # =============================================================================
    # bas niveau
    # =============================================================================

    async def _create_object(
        self, obj_class: type[SQLModel], session=None, **kwargs
    ) -> SQLModel | None:
        if not kwargs:
            raise EmptyKwargsError(
                "Aucun argument fourni pour créer l'objet : kwargs est vide."
            )
        valid_kwargs = self.validate_model_kwargs(obj_class, kwargs)
        obj = obj_class(**valid_kwargs)
    
        external = session is not None
        async with self._use_session(session) as s:
            try:
                s.add(obj)
                if external:
                    await s.flush()  # Met id dans l'objet sans commit
                else:
                    await s.commit()
                    await s.refresh(obj)
                return obj
            except IntegrityError as e:
                if not external:
                    await s.rollback()
                raise _integrity_error(e, obj_class.__name__) from e
            except Exception as e:
                if not external:
                    await s.rollback()
                print(f"   ❌ _create_object: échec de l'insertion en base "
                      f"pour {obj_class.__name__}: {type(e).__name__}: {e}")
                return None
        
    async def _update_object(
        self, obj: SQLModel, session=None, touch: bool = False, **kwargs
    ) -> bool:
        """Mise à jour partielle. Accepte une session externe (pattern _use_session).

        Avec session externe : flush uniquement (le caller gère commit/rollback).
        Sans session (interne) : commit + refresh, rollback automatique sur erreur.
        """
        if not kwargs and not touch:
            raise EmptyKwargsError(
                "Aucun argument fourni pour modifier l'objet : kwargs est vide."
            )
        forbidden = _IMMUTABLE_FIELDS & kwargs.keys()
        if forbidden:
            raise ImmutableFieldError(
                f"Champ(s) non modifiable(s) : {sorted(forbidden)}.",
                fields=sorted(forbidden),
            )
        valid_kwargs = self.validate_model_kwargs(type(obj), kwargs, partial=True)
        if "updated_at" in type(obj).model_fields:
            valid_kwargs.setdefault("updated_at", utcnow())

        if obj.id is None:
            return False

        external = session is not None
        async with self._use_session(session) as s:
            try:
                db_obj = await s.get(type(obj), obj.id)
                if db_obj is None:
                    return False
                for k, v in valid_kwargs.items():
                    setattr(db_obj, k, v)
                if external:
                    await s.flush()
                else:
                    await s.commit()
                    await s.refresh(db_obj)
            except IntegrityError as e:
                if not external:
                    await s.rollback()
                raise _integrity_error(e, type(obj).__name__) from e
            except Exception as e:
                if not external:
                    await s.rollback()
                print(f"   ❌ _update_object: échec de la mise à jour "
                      f"pour {type(obj).__name__}: {type(e).__name__}: {e}")
                return False

        for k in valid_kwargs:
            setattr(obj, k, getattr(db_obj, k))
        return True

    async def _delete_object(self, obj: SQLModel, session=None) -> bool:
        """Suppression d'un objet. Même convention de session que _update_object."""
        if obj.id is None:
            return False

        external = session is not None
        async with self._use_session(session) as s:
            try:
                db_obj = await s.get(type(obj), obj.id)
                if db_obj is None:
                    return False
                await s.delete(db_obj)
                if external:
                    await s.flush()
                else:
                    await s.commit()
                return True
            except IntegrityError as e:
                if not external:
                    await s.rollback()
                raise _integrity_error(e, type(obj).__name__, deleting=True) from e
            except Exception as e:
                if not external:
                    await s.rollback()
                print(f"   ❌ _delete_object: échec de la suppression "
                      f"pour {type(obj).__name__}: {type(e).__name__}: {e}")
                return False

    # =============================================================================
    # Validations métier (avant create/update)
    # =============================================================================

    async def _check_mentor_link(self, acount_type: AcountType, mentor_id: int | None):
        """Seul un mentoré a un mentor, et ce mentor doit être un mentor."""
        if mentor_id is None:
            return
        if acount_type != AcountType.MENTORE:
            raise MentorLinkNotAllowedError("Seul un mentoré peut avoir un mentor (mentor_id).")
        mentors = await self.list_user(
            acount_type=AcountType.MENTOR, id=mentor_id, limit=1
        )
        if not mentors:
            raise MentorNotFoundError(f"mentor_id={mentor_id} ne correspond à aucun mentor.", mentor_id=mentor_id)

    async def _check_message_consistency(self, kwargs: dict):
        source = kwargs.get("source")
        conv_id = kwargs.get("conversation_id")
        grp_id = kwargs.get("group_id")
        is_file = kwargs.get("is_file", False)
        path = kwargs.get("path")

        if source == MessageSource.USER:
            if conv_id is None:
                raise InvalidMessageError("source=user nécessite conversation_id.")
            if grp_id is not None:
                raise InvalidMessageError("source=user interdit group_id.")
        elif source == MessageSource.GROUP:
            if grp_id is None:
                raise InvalidMessageError("source=group nécessite group_id.")
            if conv_id is not None:
                raise InvalidMessageError("source=group interdit conversation_id.")

        if is_file and not path:
            raise InvalidMessageError("is_file=True nécessite path.")
        if not is_file and path:
            raise InvalidMessageError("path fourni sans is_file=True.")

        rid = kwargs.get("receiver_id")
        if rid is not None:
            try:
                json.loads(rid)
            except Exception as e:
                raise InvalidMessageError(
                    "le champ receiver_id de message doit être une string JSON valide."
                ) from e

    async def _check_group_consistency(self, kwargs: dict, session=None):
        is_community = kwargs.get("is_community", False)
        community_type = kwargs.get("community_type")
        mentor_id = kwargs.get("mentor_id")
        n_member = kwargs.get("n_member", 0)

        if is_community and community_type is None:
            raise InvalidGroupError("is_community=True nécessite community_type.")
        if not is_community and community_type is not None:
            raise InvalidGroupError("community_type fourni sans is_community=True.")
        if community_type is not None and not isinstance(community_type, CommunityType):
            raise InvalidArgumentTypeError(
                f"community_type doit être une valeur de CommunityType, "
                f"reçu {type(community_type).__name__}."
            )

        if mentor_id is not None:
            # `session` : le mentor peut être créé dans la même transaction (inscription), pas encore commité
            mentors = await self.list_user(
                acount_type=AcountType.MENTOR, id=mentor_id, limit=1, session=session
            )
            if not mentors:
                raise MentorNotFoundError(f"mentor_id={mentor_id} ne correspond à aucun mentor.", mentor_id=mentor_id)
            if not is_community:
                await self._check_mentor_capacity(mentor_id, session=session)

        if n_member < 0:
            raise InvalidGroupError("n_member doit être >= 0.")
        if n_member > MAX_GROUP and not is_community:
            raise GroupCapacityError(f"n_member ({n_member}) > MAX_GROUP ({MAX_GROUP}).")

        # is_full auto-calculé si non fourni
        if "is_full" not in kwargs:
            kwargs["is_full"] = n_member >= MAX_GROUP

    async def _check_conversation_consistency(self, kwargs: dict):
        sender_id = kwargs.get("sender_id")
        receiver_id = kwargs.get("receiver_id")
        if sender_id is not None and receiver_id is not None and sender_id == receiver_id:
            raise InvalidConversationError("sender_id et receiver_id doivent être différents.")

    async def _check_hubdoc_consistency(self, kwargs: dict):
        source = kwargs.get("source")
        group_id = kwargs.get("group_id")
        if source == HubDocSource.GROUP:
            if group_id is None:
                raise InvalidHubDocError("source=group nécessite group_id.")
        elif source == HubDocSource.PUBLIC:
            if group_id is not None:
                raise InvalidHubDocError("source=public interdit group_id.")
        if kwargs.get("sender_id") is None:
            raise InvalidHubDocError("sender_id est requis pour un HubDoc.")

    # =============================================================================
    # Utilisateurs
    # =============================================================================
    
    async def create_user(
        self, user_type: str, *_, session=None, **kwargs
    ) -> USER | None:
        acount_type = _USER_TYPES.get(user_type)
        if acount_type is None:
            return None

        if acount_type is AcountType.ADMIN and await self.admin_exists():
            raise AdminAlreadyExists()

        if "mentor_id" in kwargs:
            await self._check_mentor_link(acount_type, kwargs["mentor_id"])

        kwargs["acount_type"] = acount_type
        return await self._create_object(KplonmiUser, session=session, **kwargs)

    async def update_user(self, obj: KplonmiUser, session=None, **kwargs) -> bool:
        if not isinstance(obj, KplonmiUser):
            return False
        if "mentor_id" in kwargs:
            await self._check_mentor_link(obj.acount_type, kwargs["mentor_id"])
        return await self._update_object(obj, session=session, **kwargs)

    async def merger_object(self, obj: SQLModel) -> tuple[SQLModel | None, bool]:
        try:
            if not obj:
                return None, False
            async with self.get_session() as session:
                merged = await session.merge(obj)
                await session.commit()
                await session.refresh(merged)
                return merged, True
        except Exception as e:
            print(f"   ❌ merger_object: échec du merge "
                  f"pour {type(obj).__name__ if obj else None}: "
                  f"{type(e).__name__}: {e}")
            return None, False

    # =============================================================================
    # Messages / Conversations / Groupes / HubDocs (create/update)
    # =============================================================================
    
    async def create_message(self, session=None, **kwargs) -> Message | None:
        await self._check_message_consistency(kwargs)
        return await self._create_object(Message, session=session, **kwargs)

    async def create_conversation(self, session=None, **kwargs) -> Conversation | None:
        await self._check_conversation_consistency(kwargs)
        return await self._create_object(Conversation, session=session, **kwargs)

    async def create_group(self, session=None, **kwargs) -> Group | None:
        await self._check_group_consistency(kwargs, session=session)
        return await self._create_object(Group, session=session, **kwargs)

    async def ensure_default_communities(self) -> list[Group]:
        """Crée, si elles n'existent pas, les communautés qui doivent TOUJOURS exister
        (une pour les mentors, une pour les mentorés). Idempotent : appelé à chaque démarrage.

        L'accès à une communauté se fait par RÔLE (`can_access_group`), pas par appartenance :
        tout mentor / mentoré inscrit la voit tout de suite, et l'admin voit toutes les communautés.
        """
        result: list[Group] = []
        for name, ctype in DEFAULT_COMMUNITIES:
            existing = await self.list_groups(limit=None, is_community=True, community_type=ctype)
            if existing:
                result.append(existing[0])
                continue
            created = await self.create_group(
                name=name, is_community=True, community_type=ctype,
                mentores_id=json.dumps([]), n_member=0,
            )
            if created is not None:
                result.append(created)
        return result

    async def create_hub_docs(self, session=None, **kwargs) -> HubDoc | None:
        await self._check_hubdoc_consistency(kwargs)
        return await self._create_object(HubDoc, session=session, **kwargs)

    async def update_message(self, obj: Message, session=None, **kwargs) -> bool:
        if not isinstance(obj, Message):
            return False
        return await self._update_object(obj, session=session, **kwargs)

    async def update_conversation(self, obj: Conversation, session=None, **kwargs) -> bool:
        if not isinstance(obj, Conversation):
            return False
        return await self._update_object(obj, session=session, **kwargs)

    async def update_group(self, obj: Group, session=None, **kwargs) -> bool:
        if not isinstance(obj, Group):
            return False
        return await self._update_object(obj, session=session, **kwargs)

    async def update_hub_doc(self, obj: HubDoc, session=None, **kwargs) -> bool:
        if not isinstance(obj, HubDoc):
            return False
        return await self._update_object(obj, session=session, **kwargs)

    # =============================================================================
    # Exists
    # =============================================================================

    async def admin_exists(self) -> bool:
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(KplonmiUser.id)
                    .where(KplonmiUser.acount_type == AcountType.ADMIN)
                    .limit(1)
                )
                return result.first() is not None
        except Exception as e:
            print(f"   ❌ admin_exists: échec de la requête: "
                  f"{type(e).__name__}: {e}")
            return False

    async def email_exists(self, email: str) -> bool:
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(KplonmiUser.email)
                    .where(KplonmiUser.email == str(email))
                    .limit(1)
                )
                return result.first() is not None
        except Exception as e:
            print(f"   ❌ email_exists: échec de la requête: "
                  f"{type(e).__name__}: {e}")
            return False

    async def telephone_exists(self, telephone: str) -> bool:
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(KplonmiUser.telephone)
                    .where(KplonmiUser.telephone == str(telephone))
                    .limit(1)
                )
                return result.first() is not None
        except Exception as e:
            print(f"   ❌ telephone_exists: échec de la requête: "
                  f"{type(e).__name__}: {e}")
            return False

    async def username_exists(self, username: str) -> bool:
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(KplonmiUser.username)
                    .where(KplonmiUser.username == str(username))
                    .limit(1)
                )
                return result.first() is not None
        except Exception as e:
            print(f"   ❌ username_exists: échec de la requête: "
                  f"{type(e).__name__}: {e}")
            return False

    # =============================================================================
    # Listes
    # =============================================================================
    # Convention : les paramètres de filtre valent _UNSET par défaut.
    #   - _UNSET → pas de filtre
    #   - None   → filtre `IS NULL`
    #   - autre  → filtre `== valeur`
    # Les listes (ids, sender_ids, …) conservent None/[] = pas de filtre.
    # =============================================================================

    async def list_user(
        self,
        acount_type: AcountType | None = _UNSET,
        limit: int | None = 100,
        offset: int | None = 0,
        plan: UsagePlan | None = _UNSET,
        created_at: datetime | None = _UNSET,
        created_mean: str | None = None,
        updated_at: datetime | None = _UNSET,
        updated_mean: str | None = None,
        username: str | None = _UNSET,
        filiere: str | None = _UNSET,
        nom: str | None = _UNSET,
        prenom: str | None = _UNSET,
        email: str | None = _UNSET,
        telephone: str | None = _UNSET,
        id: int | None = _UNSET,
        mentor_id: int | None = _UNSET,
        include_deleted: bool = False,
        session=None,
    ) -> list[USER]:
        if limit == 0:
            return []

        _expect_type("acount_type", acount_type, AcountType)
        _expect_type("plan", plan, UsagePlan)
        _expect_type("created_at", created_at, datetime)
        _expect_type("updated_at", updated_at, datetime)

        U = KplonmiUser
        stmt = select(U)
        stmt = _apply_eq(
            stmt,
            (U.id, id), (U.mentor_id, mentor_id), (U.acount_type, acount_type),
            (U.plan, plan), (U.nom, nom), (U.prenom, prenom),
            (U.username, username), (U.email, email),
            (U.telephone, telephone), (U.filiere, filiere),
        )
        if not include_deleted:
            stmt = stmt.where(U.is_deleted == False)  # noqa: E712  (comptes supprimés = invisibles)
        stmt = _apply_date(stmt, U.created_at, created_at, created_mean)
        stmt = _apply_date(stmt, U.updated_at, updated_at, updated_mean)
        stmt = stmt.order_by(U.created_at)
        stmt = _apply_pagination(stmt, offset, limit)

        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())

    async def list_groups(
        self,
        limit: int | None = 100,
        session=None,
        offset: int | None = 0,
        ids: list[int] | None = None,
        user_ids: list[int] | None = None,
        mentor_id: int | None = _UNSET,
        name: str | None = _UNSET,
        is_community: bool | None = _UNSET,
        community_type: CommunityType | None = _UNSET,
        is_full: bool | None = _UNSET,
        created_at: datetime | None = _UNSET,
        created_mean: str | None = None,
        updated_at: datetime | None = _UNSET,
        updated_mean: str | None = None,
    ) -> list[Group]:
        if limit == 0:
            return []
        _expect_type("created_at", created_at, datetime)
        _expect_type("updated_at", updated_at, datetime)
        _expect_type("community_type", community_type, CommunityType)

        stmt = select(Group)
        stmt = _apply_in_int(stmt, Group.id, ids)
        stmt = _apply_eq(
            stmt,
            (Group.mentor_id, mentor_id),
            (Group.name, name),
            (Group.is_community, is_community),
            (Group.community_type, community_type),
            (Group.is_full, is_full),
        )
        # Membership : mentor explicite OU présence dans le JSON mentores_id
        if user_ids and all(isinstance(v, int) for v in user_ids):
            conds = []
            for uid in user_ids:
                conds.append(Group.mentor_id == uid)
                conds.append(_json_list_has(Group.mentores_id, uid))
            stmt = stmt.where(or_(*conds))

        stmt = _apply_date(stmt, Group.created_at, created_at, created_mean)
        stmt = _apply_date(stmt, Group.updated_at, updated_at, updated_mean)
        stmt = stmt.order_by(Group.created_at)
        stmt = _apply_pagination(stmt, offset, limit)

        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())

    async def list_conversation(
        self,
        limit: int | None = 100,
        session=None,
        offset: int | None = 0,
        ids: list[int] | None = None,
        sender_ids: list[int] | None = None,
        receiver_ids: list[int] | None = None,
        user_ids: list[int] | None = None,
        active_for: int | None = None,
        created_at: datetime | None = _UNSET,
        created_mean: str | None = None,
        updated_at: datetime | None = _UNSET,
        updated_mean: str | None = None,
        order_by_updated: bool = False,
    ) -> list[Conversation]:
        """`user_ids` : conversations où l'un de ces users est sender OU receiver.

        `order_by_updated=True` : plus récente activité d'abord (liste de conversations).
        """
        if limit == 0:
            return []
        _expect_type("created_at", created_at, datetime)
        _expect_type("updated_at", updated_at, datetime)

        stmt = select(Conversation)
        stmt = _apply_in_int(stmt, Conversation.id, ids)
        stmt = _apply_in_int(stmt, Conversation.sender_id, sender_ids)
        stmt = _apply_in_int(stmt, Conversation.receiver_id, receiver_ids)
        if user_ids and all(isinstance(v, int) for v in user_ids):
            stmt = stmt.where(or_(
                Conversation.sender_id.in_(user_ids),
                Conversation.receiver_id.in_(user_ids),
            ))
        if active_for is not None:     # conversations que ce user n'a pas quittées
            stmt = stmt.where(or_(
                and_(Conversation.sender_id == active_for, Conversation.sender_left == False),    # noqa: E712
                and_(Conversation.receiver_id == active_for, Conversation.receiver_left == False),  # noqa: E712
            ))
        stmt = _apply_date(stmt, Conversation.created_at, created_at, created_mean)
        stmt = _apply_date(stmt, Conversation.updated_at, updated_at, updated_mean)
        if order_by_updated:
            stmt = stmt.order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        else:
            stmt = stmt.order_by(Conversation.created_at)
        stmt = _apply_pagination(stmt, offset, limit)

        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())
    
    async def list_messages(
        self,
        limit: int | None = 100,
        session=None,
        offset: int | None = 0,
        ids: list[int] | None = None,
        conversation_ids: list[int] | None = None,
        group_ids: list[int] | None = None,
        sender_ids: list[int] | None = None,
        receiver_ids: list[int] | None = None,
        created_at: datetime | None = _UNSET,
        created_mean: str | None = None,
        updated_at: datetime | None = _UNSET,
        updated_mean: str | None = None,
        is_file_only: bool = False,
        source: MessageSource | None = _UNSET,
        after_id: int | None = None,
    ) -> list[Message]:
        """`after_id` : rattrapage après une coupure (les messages d'id > after_id, du plus ancien au plus récent)."""
        if limit == 0:
            return []
        _expect_type("created_at", created_at, datetime)
        _expect_type("updated_at", updated_at, datetime)
        _expect_type("source", source, MessageSource)

        stmt = select(Message)
        stmt = _apply_in_int(stmt, Message.id, ids)
        if after_id is not None:
            stmt = stmt.where(Message.id > after_id)
        stmt = _apply_in_int(stmt, Message.group_id, group_ids)
        stmt = _apply_in_int(stmt, Message.conversation_id, conversation_ids)
        stmt = _apply_in_int(stmt, Message.sender_id, sender_ids)
        stmt = _apply_contains_any(stmt, Message.receiver_id, receiver_ids)

        if is_file_only:
            stmt = stmt.where(Message.is_file.is_(True))
        if source is not _UNSET:
            if source is None:
                stmt = stmt.where(Message.source.is_(None))
            else:
                stmt = stmt.where(Message.source == source)

        stmt = _apply_date(stmt, Message.created_at, created_at, created_mean)
        stmt = _apply_date(stmt, Message.updated_at, updated_at, updated_mean)
        stmt = stmt.order_by(Message.created_at, Message.id)
        stmt = _apply_pagination(stmt, offset, limit)

        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())

    async def list_hub_docs(
        self,
        limit: int | None = 100,
        session=None,
        offset: int | None = 0,
        ids: list[int] | None = None,
        group_ids: list[int] | None = None,
        sender_ids: list[int] | None = None,
        source: HubDocSource | None = _UNSET,
        created_at: datetime | None = _UNSET,
        created_mean: str | None = None,
        updated_at: datetime | None = _UNSET,
        updated_mean: str | None = None,
    ) -> list[HubDoc]:
        if limit == 0:
            return []
        _expect_type("created_at", created_at, datetime)
        _expect_type("updated_at", updated_at, datetime)
        _expect_type("source", source, HubDocSource)

        stmt = select(HubDoc)
        stmt = _apply_in_int(stmt, HubDoc.id, ids)
        stmt = _apply_in_int(stmt, HubDoc.group_id, group_ids)
        stmt = _apply_in_int(stmt, HubDoc.sender_id, sender_ids)
        if source is not _UNSET:
            if source is None:
                stmt = stmt.where(HubDoc.source.is_(None))
            else:
                stmt = stmt.where(HubDoc.source == source)
        stmt = _apply_date(stmt, HubDoc.created_at, created_at, created_mean)
        stmt = _apply_date(stmt, HubDoc.updated_at, updated_at, updated_mean)
        stmt = stmt.order_by(HubDoc.created_at)
        stmt = _apply_pagination(stmt, offset, limit)

        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())

    async def list_available_mentor(self) -> None | dict:
        results = {}
        async with self.get_session() as session:
            mentors = await self.list_user(
                session=session, acount_type=AcountType.MENTOR, limit=None
            )
            for mentor in mentors:
                groups = await self.list_groups(
                    session=session, limit=None,
                    mentor_id=mentor.id, is_community=False,
                )
                total_rest = 0
                total_size = 0
                for group in groups:
                    if group.is_full:
                        continue
                    total_rest += (MAX_GROUP - group.n_member)
                    total_size += group.n_member
                    d = results.setdefault(mentor.id, {})
                    d = d.setdefault("groups", {})
                    d[group.id] = {
                        "rest": MAX_GROUP - group.n_member,
                        "size": group.n_member,
                    }
                if total_rest > 0:
                    results.setdefault(mentor.id, {}).update({
                        "max_per_group": MAX_GROUP,
                        "size": total_size,
                        "rest": total_rest,
                        "mentor": mentor,
                        "mentor_id": mentor.id,
                    })
        return results

    async def list_mentores_groups_without_mentor(
        self, session=None,
        include_full: bool = False,
        limit: int | None = 100,
        offset: int | None = 0,
    ) -> list[Group]:
        """Groupes sans mentor. `include_full=True` inclut aussi les groupes pleins."""
        kwargs = {
            "mentor_id": None, 
            "limit": limit,
            "offset": offset,
            "session": session,
        }
        if not include_full:
            kwargs["is_full"] = False
        return await self.list_groups(**kwargs)

    # =============================================================================
    #     Gestion des groupes
    # =============================================================================

    async def add_to_group(
        self, id: int,
        user_id: list[int],
        session=None,
    ) -> tuple[bool, list[int]]:
        """Ajoute les users demandés au groupe `id` (ignore doublons, inconnus et rôles non admis).

        Groupe de mentorat : seuls les bacheliers (mentorés) entrent comme membres ;
        communauté : selon la règle d'accès du type de communauté.
        Retourne (succès, users effectivement ajoutés). Un bachelier peut être dans
        plusieurs groupes (pas de limite côté bachelier).

        Raises:
            GroupFullError: le groupe de mentorat est déjà complet.
        """
        external = session is not None
        try:
            async with self._use_session(session) as s:
                groups = await self.list_groups(ids=[id], session=s, limit=1)
                if not groups:
                    return False, []
                group = groups[0]
                if group.is_full and not group.is_community:
                    raise GroupFullError(
                        f"Le groupe {group.id} est complet ({MAX_GROUP} bacheliers).",
                        group_id=group.id,
                    )

                raw = group.mentores_id
                if raw:
                    try:
                        parsed = json.loads(raw)
                        ms_ids = list(parsed) if isinstance(parsed, list) else []
                    except Exception:
                        return False, []
                else:
                    ms_ids = []

                keeped: list[int] = []
                for uid in user_id:
                    if not isinstance(uid, int):
                        continue
                    if uid in ms_ids:
                        continue
                    if not group.is_community and len(ms_ids) + 1 > MAX_GROUP:
                        break
                    users = await self.list_user(id=uid, session=s, limit=1)
                    if not users:
                        continue
                    if group.is_community:
                        if not self.can_access_group(group, users[0]):
                            continue
                    elif users[0].acount_type != AcountType.MENTORE:
                        continue
                    ms_ids.append(uid)
                    keeped.append(uid)

                if not keeped:
                    return False, []

                okay = await self.update_group(
                    group,
                    session=s,
                    mentores_id=json.dumps(ms_ids),
                    n_member=len(ms_ids),
                    is_full=(not group.is_community and len(ms_ids) >= MAX_GROUP),
                )
                if not okay:
                    if not external:
                        await s.rollback()
                    return False, []

                if not external:
                    await s.commit()
                return True, keeped
        except DBError:
            raise
        except Exception as e:
            print(f"   ❌ add_to_group: {type(e).__name__}: {e}")
            return False, []

    async def _check_mentor_capacity(
        self, mentor_id: int, exclude_group_id: int | None = None, session=None
    ) -> None:
        """Un mentor anime au plus MAX_GROUPS_PER_MENTOR groupes de mentorat (défaut 1).

        Les communautés ne comptent pas. `exclude_group_id` : le groupe qu'on est en train
        d'attribuer (pour ne pas se compter soi-même).
        """
        mine = await self.list_groups(
            session=session, limit=None, mentor_id=mentor_id, is_community=False,
        )
        others = [g for g in mine if g.id != exclude_group_id]
        if len(others) >= MAX_GROUPS_PER_MENTOR:
            raise MentorGroupLimitError(
                f"Le mentor {mentor_id} anime déjà {len(others)} groupe(s) "
                f"(maximum {MAX_GROUPS_PER_MENTOR}).",
                mentor_id=mentor_id,
            )

    async def add_mentor_to_group(
        self, id: int,
        mentor_id: int,
        replace_mentor: bool = False,
        session=None,
    ) -> bool:
        """Attribue (ou remplace, si autorisé) le mentor d'un groupe.

        Raises:
            MentorGroupLimitError: ce mentor anime déjà MAX_GROUPS_PER_MENTOR groupes.
        """
        external = session is not None
        try:
            async with self._use_session(session) as s:
                groups = await self.list_groups(ids=[id], session=s, limit=1)
                if not groups:
                    return False
                group = groups[0]

                if group.mentor_id == mentor_id:
                    return True  # idempotent
                if group.mentor_id is not None and not replace_mentor:
                    return False

                mentors = await self.list_user(
                    acount_type=AcountType.MENTOR, id=mentor_id, session=s, limit=1
                )
                if not mentors:
                    return False

                if not group.is_community:
                    await self._check_mentor_capacity(
                        mentor_id, exclude_group_id=group.id, session=s
                    )

                okay = await self.update_group(
                    group, session=s, mentor_id=mentor_id
                )
                if not okay:
                    if not external:
                        await s.rollback()
                    return False

                if not external:
                    await s.commit()
                return True
        except DBError:
            raise
        except Exception as e:
            print(f"   ❌ add_mentor_to_group: {type(e).__name__}: {e}")
            return False

    async def remove_from_group(
        self, id: int,
        user_id: list[int],
        delete_if_empty: bool = True,
        session=None,
    ) -> tuple[bool, list[int]]:
        """Retire les users demandés du groupe `id`.

        - `delete_if_empty=True` : si le groupe devient vide (n_member=0), il est supprimé.
        - `delete_if_empty=False` : le groupe reste, vide.

        Retourne (succès, users effectivement retirés).
        """
        external = session is not None
        try:
            async with self._use_session(session) as s:
                groups = await self.list_groups(ids=[id], session=s, limit=1)
                if not groups:
                    return False, []
                group = groups[0]

                raw = group.mentores_id
                if raw:
                    try:
                        parsed = json.loads(raw)
                        ms_ids = list(parsed) if isinstance(parsed, list) else []
                    except Exception:
                        return False, []
                else:
                    ms_ids = []

                removed: list[int] = []
                for uid in user_id:
                    if not isinstance(uid, int):
                        continue
                    if uid in ms_ids:
                        ms_ids.remove(uid)
                        removed.append(uid)

                if not removed:
                    return False, []

                # Cas « dernier membre » : on supprime le groupe si demandé.
                if len(ms_ids) == 0 and delete_if_empty:
                    okay = await self._delete_object(group, session=s)
                    if not okay:
                        if not external:
                            await s.rollback()
                        return False, removed
                    if not external:
                        await s.commit()
                    return True, removed

                okay = await self.update_group(
                    group,
                    session=s,
                    mentores_id=json.dumps(ms_ids),
                    n_member=len(ms_ids),
                    is_full=False,
                )
                if not okay:
                    if not external:
                        await s.rollback()
                    return False, []

                if not external:
                    await s.commit()
                return True, removed
        except Exception as e:
            print(f"   ❌ remove_from_group: {type(e).__name__}: {e}")
            return False, []

    async def group_move_user(
        self,
        user_id: int,
        from_id: int,
        to_id: int,
        delete_source_if_empty: bool = True,
        session=None,
    ) -> bool:
        """Déplace un utilisateur d'un groupe à un autre de façon atomique.

        - Retire `user_id` de `from_id`.
        - Ajoute `user_id` à `to_id`.
        - Si la cible n'existe pas, est pleine, ou si le user n'est pas
          dans la source : rien n'est fait, retourne False.
        - `delete_source_if_empty=True` supprime la source si elle devient vide.

        Tout se passe dans une seule transaction : en cas d'échec
        intermédiaire, on rollback pour ne laisser aucun état partiel.
        """
        if from_id == to_id:
            return False

        external = session is not None
        try:
            async with self._use_session(session) as s:
                # --- Source ---
                src_list = await self.list_groups(ids=[from_id], session=s, limit=1)
                if not src_list:
                    return False
                src = src_list[0]

                raw = src.mentores_id
                if raw:
                    try:
                        parsed = json.loads(raw)
                        src_members = list(parsed) if isinstance(parsed, list) else []
                    except Exception:
                        return False
                else:
                    src_members = []

                if user_id not in src_members:
                    return False

                # --- Cible ---
                dst_list = await self.list_groups(ids=[to_id], session=s, limit=1)
                if not dst_list:
                    return False
                dst = dst_list[0]
                if dst.is_full:
                    return False

                dst_raw = dst.mentores_id
                if dst_raw:
                    try:
                        parsed = json.loads(dst_raw)
                        dst_members = list(parsed) if isinstance(parsed, list) else []
                    except Exception:
                        return False
                else:
                    dst_members = []

                if user_id in dst_members:
                    return False  # déjà présent, rien à faire

                # --- Application ---
                src_members.remove(user_id)
                dst_members.append(user_id)

                # 1) Mise à jour de la cible
                ok_dst = await self.update_group(
                    dst,
                    session=s,
                    mentores_id=json.dumps(dst_members),
                    n_member=len(dst_members),
                    is_full=len(dst_members) >= MAX_GROUP,
                )
                if not ok_dst:
                    if not external:
                        await s.rollback()
                    return False

                # 2) Mise à jour / suppression de la source
                if len(src_members) == 0 and delete_source_if_empty:
                    ok_src = await self._delete_object(src, session=s)
                else:
                    ok_src = await self.update_group(
                        src,
                        session=s,
                        mentores_id=json.dumps(src_members),
                        n_member=len(src_members),
                        is_full=False,
                    )
                if not ok_src:
                    if not external:
                        await s.rollback()
                    return False

                if not external:
                    await s.commit()
                return True
        except Exception as e:
            print(f"   ❌ group_move_user: {type(e).__name__}: {e}")
            return False

    # =============================================================================
    #     Suppressions
    # =============================================================================

    async def delete_user(self, obj: KplonmiUser, session=None) -> bool:
        """Supprime un utilisateur.

        Refuse de supprimer :
        - un admin (garde-fou métier, l'unicité de l'admin doit rester contrôlée) ;
        - un mentor qui a encore des mentorés rattachés (`mentor_id` pointant sur lui).
        """
        if not isinstance(obj, KplonmiUser):
            return False
        if obj.acount_type == AcountType.ADMIN:
            print("   ❌ delete_user: suppression d'un admin refusée.")
            return False
        if obj.id is None:
            return False

        external = session is not None
        try:
            async with self._use_session(session) as s:
                # Un mentor avec des mentorés ne peut pas être supprimé.
                if obj.acount_type == AcountType.MENTOR:
                    mentores = await self.list_user(
                        mentor_id=obj.id, session=s, limit=1
                    )
                    if mentores:
                        print(
                            f"   ❌ delete_user: le mentor {obj.id} a encore "
                            f"des mentorés rattachés."
                        )
                        return False

                okay = await self._delete_object(obj, session=s)
                if not okay:
                    if not external:
                        await s.rollback()
                    return False

                if not external:
                    await s.commit()
                return True
        except Exception as e:
            print(f"   ❌ delete_user: {type(e).__name__}: {e}")
            return False

    async def delete_message(self, obj: Message, session=None) -> bool:
        if not isinstance(obj, Message):
            return False
        return await self._delete_object(obj, session=session)

    async def delete_conversation(self, obj: Conversation, session=None) -> bool:
        if not isinstance(obj, Conversation):
            return False
        return await self._delete_object(obj, session=session)

    async def delete_group(self, obj: Group, session=None) -> bool:
        if not isinstance(obj, Group):
            return False
        return await self._delete_object(obj, session=session)

    async def delete_hub_doc(self, obj: HubDoc, session=None) -> bool:
        if not isinstance(obj, HubDoc):
            return False
        return await self._delete_object(obj, session=session)

    # =============================================================================
    #     Accès, membres, conversations d'un utilisateur
    # =============================================================================

    @staticmethod
    def group_member_ids(group: Group) -> list[int]:
        """Ids des membres d'un groupe : bacheliers (JSON) + mentor s'il y en a un."""
        try:
            ids = json.loads(group.mentores_id or "[]")
        except Exception:
            ids = []
        ids = [i for i in ids if isinstance(i, int)] if isinstance(ids, list) else []
        if group.mentor_id is not None and group.mentor_id not in ids:
            ids.append(group.mentor_id)
        return ids

    @staticmethod
    def can_access_group(group: Group, user: KplonmiUser) -> bool:
        """Règle d'accès (lecture ET écriture) : seules ces règles changent d'un type de groupe à l'autre.

        - groupe de mentorat : être membre (bachelier ou mentor du groupe) ;
        - communauté : selon le rôle (mentors / bacheliers / ouvert), l'admin partout.
        """
        if user.acount_type == AcountType.ADMIN:       # CORRIGÉ : l'admin intervient aussi dans les groupes de mentorat
            return True
        if group.is_community:
            return user.acount_type in _COMMUNITY_ROLES.get(group.community_type, set())
        return user.id in DBManager.group_member_ids(group)

    async def _user_or_raise(self, user_id: int, session=None) -> KplonmiUser:
        users = await self.list_user(id=user_id, limit=1, session=session)
        if not users:
            raise UserNotFoundError(f"Utilisateur introuvable (id={user_id}).", user_id=user_id)
        return users[0]

    async def get_group_for_user(self, group_id: int, user_id: int, session=None) -> Group:
        """Retourne le groupe si `user_id` y a accès, sinon lève une erreur nommée."""
        groups = await self.list_groups(ids=[group_id], limit=1, session=session)
        if not groups:
            raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
        user = await self._user_or_raise(user_id, session)
        if not self.can_access_group(groups[0], user):
            raise NotInGroupError(
                f"L'utilisateur {user_id} n'a pas accès au groupe {group_id}.",
                group_id=group_id, user_id=user_id,
            )
        return groups[0]

    async def get_conversation_for_user(
        self, conversation_id: int, user_id: int, session=None
    ) -> Conversation:
        convs = await self.list_conversation(ids=[conversation_id], limit=1, session=session)
        if not convs:
            raise ConversationNotFoundError(
                f"Conversation introuvable (id={conversation_id}).", conversation_id=conversation_id
            )
        c = convs[0]
        left = (c.sender_id == user_id and c.sender_left) or (c.receiver_id == user_id and c.receiver_left)
        if user_id not in (c.sender_id, c.receiver_id) or left:
            raise NotInConversationError(
                f"L'utilisateur {user_id} ne fait pas partie de la conversation {conversation_id}.",
                conversation_id=conversation_id, user_id=user_id,
            )
        return convs[0]

    async def find_conversation_between(
        self, user_a: int, user_b: int, session=None
    ) -> Conversation | None:
        """Conversation entre deux users, quel que soit le sens (A→B ou B→A)."""
        async with self._use_session(session) as s:
            stmt = select(Conversation).where(or_(
                and_((Conversation.sender_id == user_a), (Conversation.receiver_id == user_b)),
                and_((Conversation.sender_id == user_b), (Conversation.receiver_id == user_a)),
            ), Conversation.sender_left == False, Conversation.receiver_left == False).limit(1)  # noqa: E712
            result = await s.execute(stmt)
            return result.scalars().first()

    async def list_user_conversations(
        self, user_id: int, limit: int | None = 100, offset: int | None = 0, session=None
    ) -> list[Conversation]:
        """Conversations d'un utilisateur (sender OU receiver), activité récente d'abord."""
        await self._user_or_raise(user_id, session)
        return await self.list_conversation(
            active_for=user_id, limit=limit, offset=offset,
            order_by_updated=True, session=session,
        )

    async def group_recipient_ids(
        self, group: Group, exclude_id: int | None = None, session=None
    ) -> list[int]:
        """Ids qui doivent recevoir un message du groupe (sans `exclude_id`).

        Communauté : tous les comptes dont le rôle y donne accès.
        Groupe de mentorat : ses membres.
        """
        if group.is_community:
            roles = set(_COMMUNITY_ROLES.get(group.community_type, set())) | {AcountType.ADMIN}
            ids: list[int] = []
            for role in roles:
                users = await self.list_user(acount_type=role, limit=None, session=session)
                ids.extend(u.id for u in users)
        else:
            ids = self.group_member_ids(group)
        return [i for i in dict.fromkeys(ids) if i != exclude_id]

    # =============================================================================
    #     Envoi de messages (texte) : conversation, groupe, message système
    # =============================================================================

    @staticmethod
    def _clean_content(content) -> str:
        """Texte non vide. Aucune limite de longueur ici : le plafond est au niveau
        du transport (ws_max_size d'uvicorn pour le WebSocket)."""
        if not isinstance(content, str):
            raise InvalidMessageError("Le contenu du message doit être un texte.")
        text = content.strip()
        if not text:
            raise InvalidMessageError("Message vide.")
        return text

    async def send_conversation_message(
        self, conversation_id: int, sender_id: int, content: str, session=None,
    ) -> Message:
        """Enregistre un message dans une conversation (sender doit en faire partie).

        Met aussi à jour `updated_at` de la conversation. Atomique.
        """
        text = self._clean_content(content)
        external = session is not None
        async with self._use_session(session) as s:
            conv = await self.get_conversation_for_user(conversation_id, sender_id, session=s)
            if conv.sender_left or conv.receiver_left:
                raise ConversationClosedError(
                    f"Conversation {conversation_id} fermée.", conversation_id=conversation_id)
            other = conv.receiver_id if conv.sender_id == sender_id else conv.sender_id
            msg = await self.create_message(
                session=s, content=text, source=MessageSource.USER,
                conversation_id=conversation_id, sender_id=sender_id,
                receiver_id=json.dumps([other]),
            )
            if msg is None:
                raise PersistenceError("Message non enregistré.")
            await self._update_object(conv, session=s, touch=True)
            if not external:
                await s.commit()
            return msg
    
    async def send_group_message(
        self, group_id: int, sender_id: int, content: str, session=None
    ) -> Message:
        """Enregistre un message dans un groupe ou une communauté (selon les règles d'accès)."""
        text = self._clean_content(content)
        external = session is not None
        async with self._use_session(session) as s:
            group = await self.get_group_for_user(group_id, sender_id, session=s)
            if group.is_community:
                receivers: list[int] = []     # audience ouverte : pas de liste figée
            else:
                receivers = [i for i in self.group_member_ids(group) if i != sender_id]
            msg = await self.create_message(
                session=s, content=text, source=MessageSource.GROUP,
                group_id=group_id, sender_id=sender_id,
                receiver_id=json.dumps(receivers),
            )
            if msg is None:
                raise PersistenceError("Message non enregistré.")
            await self._update_object(group, session=s, touch=True)
            if not external:
                await s.commit()
            return msg

    async def post_system_message(self, group_id: int, content: str, session=None) -> Message:
        """Message automatique (sans expéditeur) dans un groupe : ex. accueil du mentor.

        `sender_id` vaut toujours None : c'est le marqueur « message système »
        (le frontend l'affiche avec le nom de la plateforme).
        """
        text = self._clean_content(content)
        external = session is not None
        async with self._use_session(session) as s:
            groups = await self.list_groups(ids=[group_id], limit=1, session=s)
            if not groups:
                raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
            group = groups[0]
            msg = await self.create_message(
                session=s, content=text, source=MessageSource.GROUP,
                group_id=group_id, sender_id=None,
                receiver_id=json.dumps(self.group_member_ids(group)),
            )
            if msg is None:
                raise PersistenceError("Message non enregistré.")
            await self._update_object(group, session=s, touch=True)
            if not external:
                await s.commit()
            return msg
    
    async def announce_mentor_arrival(
        self, group_id: int, mentor_id: int, session=None
    ) -> Message:
        """Message d'accueil automatique quand un mentor rejoint un groupe (cahier §3.5)."""
        mentor = await self._user_or_raise(mentor_id, session)
        return await self.post_system_message(
            group_id,
            f"Bienvenue ! {mentor.username} est votre mentor et vient de rejoindre le groupe.",   # username : anonymat
            session=session,
        )

    # =============================================================================
    #     Questionnaires et réponses ANONYMES
    # =============================================================================
    # Anonymat par construction : `Responses` ne contient ni user_id ni date précise ;
    # « qui a répondu » est dans `QuestionParticipant` (table sans rowid, sans date).
    
    async def create_question(
        self, owner_id: int, content: str, title: str = "",
        group_id: int | None = None, period: str | None = None, session=None,
    ) -> Questions:
        try:
            parsed = json.loads(content)
        except Exception as e:
            raise InvalidQuestionError("Le contenu du questionnaire doit être du JSON valide.") from e
        if not isinstance(parsed, dict):
            raise InvalidQuestionError("Le contenu du questionnaire doit être un objet JSON.")
        external = session is not None
        async with self._use_session(session) as s:
            await self._user_or_raise(owner_id, s)
            if group_id is not None and not await self.list_groups(ids=[group_id], limit=1, session=s):
                raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
            q = await self._create_object(
                Questions, session=s, content=content, title=title,
                owner_id=owner_id, group_id=group_id, period=period,
            )
            if q is None:
                raise PersistenceError("Questionnaire non enregistré.")
            if not external:
                await s.commit()
            return q
    
    async def list_questions(
        self,
        limit: int | None = 100, offset: int | None = 0, session=None,
        ids: list[int] | None = None, owner_ids: list[int] | None = None,
        group_ids: list[int] | None = None,
        is_open: bool | None = _UNSET, period: str | None = _UNSET,
    ) -> list[Questions]:
        if limit == 0:
            return []
        stmt = select(Questions)
        stmt = _apply_in_int(stmt, Questions.id, ids)
        stmt = _apply_in_int(stmt, Questions.owner_id, owner_ids)
        stmt = _apply_in_int(stmt, Questions.group_id, group_ids)
        stmt = _apply_eq(stmt, (Questions.is_open, is_open), (Questions.period, period))
        stmt = stmt.order_by(Questions.created_at.desc(), Questions.id.desc())
        stmt = _apply_pagination(stmt, offset, limit)
        async with self._use_session(session) as s:
            result = await s.execute(stmt)
            return list(result.scalars().all())
    
    async def _question_or_raise(self, question_id: int, session=None) -> Questions:
        qs = await self.list_questions(ids=[question_id], limit=1, session=session)
        if not qs:
            raise QuestionNotFoundError(
                f"Questionnaire introuvable (id={question_id}).", question_id=question_id
            )
        return qs[0]

    async def update_question(self, obj: Questions, session=None, **kwargs) -> bool:
        if not isinstance(obj, Questions):
            return False
        if "content" in kwargs:
            content = kwargs["content"]
            try:
                parsed = json.loads(content)
            except Exception as e:
                raise InvalidQuestionError("Le contenu du questionnaire doit être du JSON valide.") from e
            if not isinstance(parsed, dict):
                raise InvalidQuestionError("Le contenu du questionnaire doit être un objet JSON.")
        return await self._update_object(obj, session=session, **kwargs)

    async def close_question(self, question_id: int, session=None) -> Questions:
        """Clôture : plus aucune réponse acceptée."""
        external = session is not None
        async with self._use_session(session) as s:
            q = await self._question_or_raise(question_id, s)
            if not await self._update_object(q, session=s, is_open=False):
                raise PersistenceError("Clôture impossible.")
            if not external:
                await s.commit()
            return q

    async def delete_question(self, obj: Questions, session=None) -> bool:
        if not isinstance(obj, Questions):
            return False
        return await self._delete_object(obj, session=session)

    async def has_responded(self, question_id: int, user_id: int, session=None) -> bool:
        async with self._use_session(session) as s:
            result = await s.execute(
                select(QuestionParticipant.user_id).where(
                    QuestionParticipant.question_id == question_id,
                    QuestionParticipant.user_id == user_id,
                ).limit(1)
            )
            return result.first() is not None
    
    async def submit_response(
        self, question_id: int, respondent_id: int, content: str, session=None
    ) -> Responses:
        """Enregistre une réponse anonyme.

        `respondent_id` sert UNIQUEMENT à vérifier le droit de répondre et à marquer
        « a répondu » ; il n'est jamais écrit dans la ligne de réponse.
        """
        try:
            if not isinstance(json.loads(content), dict):
                raise ValueError
        except Exception as e:
            raise InvalidResponseError("La réponse doit être un objet JSON valide.") from e
        external = session is not None
        async with self._use_session(session) as s:
            q = await self._question_or_raise(question_id, s)
            if not q.is_open:
                raise QuestionClosedError(f"Le questionnaire {question_id} est clos.")
            user = await self._user_or_raise(respondent_id, s)
            if q.group_id is not None:
                groups = await self.list_groups(ids=[q.group_id], limit=1, session=s)
                if not groups or respondent_id not in self.group_member_ids(groups[0]) \
                        or user.acount_type != AcountType.MENTORE:
                    raise NotInGroupError(
                        "Seuls les bacheliers du groupe visé peuvent répondre.",
                        question_id=question_id,
                    )
            if await self.has_responded(question_id, respondent_id, session=s):
                raise AlreadyRespondedError()

            s.add(QuestionParticipant(question_id=question_id, user_id=respondent_id))
            period = q.period or utcnow().strftime("%Y-%m")
            resp = await self._create_object(
                Responses, session=s, content=content, question_id=question_id, period=period,
            )
            if resp is None:
                raise PersistenceError("Réponse non enregistrée.")
            if not external:
                await s.commit()
            return resp

    async def count_responses(self, question_id: int, session=None) -> int:
        async with self._use_session(session) as s:
            result = await s.execute(
                select(func.count(Responses.id)).where(Responses.question_id == question_id)
            )
            return int(result.scalar() or 0)

    async def list_response_contents(self, question_id: int, session=None) -> list[str]:
        """Contenus bruts des réponses, dans un ordre ALÉATOIRE (jamais l'ordre d'arrivée)."""
        async with self._use_session(session) as s:
            result = await s.execute(
                select(Responses.content).where(Responses.question_id == question_id)
            )
            contents = [row[0] for row in result.all()]
        random.shuffle(contents)
        return contents

    # =============================================================================
    #     Départs et suppressions (logique temporaire, à valider avec le client)
    # =============================================================================
    # Les fonctions qui suppriment des lignes retournent la liste des fichiers à effacer
    # du disque : [(kind, nom_de_fichier)], kind ∈ conv_group_doc | group_hub | public_hub | profile_img.
    # L'effacement des fichiers se fait APRÈS le commit, côté API (au mieux).

    async def _is_admin(self, user_id: int, session=None) -> bool:
        users = await self.list_user(id=user_id, limit=1, session=session)
        return bool(users) and users[0].acount_type == AcountType.ADMIN

    async def _leave_conversation(self, conv: Conversation, user_id: int, session) -> tuple[bool, list]:
        """Marque le côté de `user_id` comme parti ; purge la conversation si les deux sont partis."""
        if conv.sender_id == user_id:
            await self._update_object(conv, session=session, sender_left=True)
        else:
            await self._update_object(conv, session=session, receiver_left=True)
        if not (conv.sender_left and conv.receiver_left):
            return False, []
        msgs = await self.list_messages(session=session, limit=None, conversation_ids=[conv.id])
        files = [("conv_group_doc", m.path) for m in msgs if m.is_file and m.path]
        await self._delete_object(conv, session=session)     # supprime aussi ses messages (cascade)
        return True, files

    async def leave_conversation(
        self, conversation_id: int, user_id: int, session=None
    ) -> tuple[bool, list]:
        """Quitter une conversation. Retourne (conversation_purgée, fichiers_à_effacer).

        Le premier qui part ferme la conversation (l'autre peut relire, plus écrire) ;
        quand le second part aussi, la conversation et ses messages sont supprimés.
        """
        external = session is not None
        async with self._use_session(session) as s:
            conv = await self.get_conversation_for_user(conversation_id, user_id, session=s)
            result = await self._leave_conversation(conv, user_id, s)
            if not external:
                await s.commit()
            return result

    async def _remove_member(self, group: Group, user_id: int, session) -> None:
        """Retire un bachelier ou le mentor d'un groupe de mentorat (le groupe est conservé)."""
        members = json.loads(group.mentores_id or "[]")
        if user_id == group.mentor_id:
            await self._update_object(group, session=session, mentor_id=None)
            await self.post_system_message(group.id, "Le mentor a quitté le groupe.", session=session)
        elif user_id in members:
            members.remove(user_id)
            await self._update_object(
                group, session=session, mentores_id=json.dumps(members),
                n_member=len(members), is_full=False,
            )

    @staticmethod
    def clean_group_name(name) -> str:
        """Nom de groupe : texte non vide, GROUP_NAME_MAX caractères au plus."""
        if not isinstance(name, str) or not name.strip():
            raise InvalidGroupError("Le nom du groupe est obligatoire.")
        name = " ".join(name.split())
        if len(name) > GROUP_NAME_MAX:
            raise InvalidGroupError(f"Nom de groupe trop long ({len(name)} > {GROUP_NAME_MAX}).")
        return name

    async def rename_group(self, actor_id: int, group_id: int, name: str, session=None) -> Group:
        """Renommer un groupe : l'admin, ou le mentor de ce groupe."""
        name = self.clean_group_name(name)
        external = session is not None
        async with self._use_session(session) as s:
            groups = await self.list_groups(ids=[group_id], limit=1, session=s)
            if not groups:
                raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
            group = groups[0]
            if group.mentor_id != actor_id and not await self._is_admin(actor_id, s):
                raise GroupManagerOnlyError()
            await self._update_object(group, session=s, name=name)
            if not external:
                await s.commit()
            return group

    async def leave_group(self, group_id: int, user_id: int, session=None) -> Group:
        """Un membre (bachelier ou mentor) quitte un groupe de mentorat. Pas pour les communautés."""
        external = session is not None
        async with self._use_session(session) as s:
            groups = await self.list_groups(ids=[group_id], limit=1, session=s)
            if not groups:
                raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
            group = groups[0]
            if group.is_community:
                raise InvalidGroupError("On ne quitte pas une communauté (l'accès dépend du rôle).")
            if user_id not in self.group_member_ids(group):
                raise NotInGroupError(
                    f"L'utilisateur {user_id} n'est pas membre du groupe {group_id}.",
                    group_id=group_id, user_id=user_id)
            await self._remove_member(group, user_id, s)
            if not external:
                await s.commit()
            return group

    async def delete_group_as(self, actor_id: int, group_id: int, session=None) -> list:
        """Suppression d'un groupe ou d'une communauté : ADMIN uniquement.

        Supprime le groupe, ses messages et ses documents ; les questionnaires qui le visaient
        sont clôturés et détachés (leurs résultats sont conservés).
        """
        external = session is not None
        async with self._use_session(session) as s:
            if not await self._is_admin(actor_id, s):
                raise AdminOnlyError()
            groups = await self.list_groups(ids=[group_id], limit=1, session=s)
            if not groups:
                raise GroupNotFoundError(f"Groupe introuvable (id={group_id}).", group_id=group_id)
            group = groups[0]
            msgs = await self.list_messages(session=s, limit=None, group_ids=[group_id])
            files = [("conv_group_doc", m.path) for m in msgs if m.is_file and m.path]
            for d in await self.list_hub_docs(session=s, limit=None, group_ids=[group_id]):
                if d.path:
                    files.append(("group_hub", d.path))
            await s.execute(sa_update(Questions).where(Questions.group_id == group_id)
                            .values(group_id=None, is_open=False))
            await self._delete_object(group, session=s)       # messages + hub docs en cascade
            if not external:
                await s.commit()
            return files

    async def delete_hub_doc_as(self, actor_id: int, hub_id: int, session=None) -> list:
        """Suppression d'un document du hub : son propriétaire ou l'admin."""
        external = session is not None
        async with self._use_session(session) as s:
            docs = await self.list_hub_docs(ids=[hub_id], limit=1, session=s)
            if not docs:
                raise HubDocNotFoundError(f"Document introuvable (id={hub_id}).", hub_id=hub_id)
            doc = docs[0]
            if doc.sender_id != actor_id and not await self._is_admin(actor_id, s):
                raise NotOwnerError()
            kind = "group_hub" if doc.source == HubDocSource.GROUP else "public_hub"
            files = [(kind, doc.path)] if doc.path else []
            await self._delete_object(doc, session=s)
            if not external:
                await s.commit()
            return files

    async def delete_account(self, actor_id: int, user_id: int, session=None) -> list:
        """Suppression d'un compte (par lui-même ou l'admin) : anonymisation, la ligne est conservée.

        Avant : ses mentorés n'ont plus de mentor ; il quitte ses groupes (et ses
        conversations, purgées si l'autre est déjà parti). Ensuite le compte est vidé de
        toute donnée personnelle et ses identifiants sont libérés.
        """
        external = session is not None
        async with self._use_session(session) as s:
            target = await self._user_or_raise(user_id, s)
            if actor_id != user_id and not await self._is_admin(actor_id, s):
                raise AdminOnlyError("Seul l'utilisateur lui-même ou l'administrateur peut supprimer un compte.")
            if target.acount_type == AcountType.ADMIN:
                raise AdminProtectedError()

            files: list = []
            # 1. mentorés sans mentor
            await s.execute(sa_update(KplonmiUser).where(KplonmiUser.mentor_id == user_id)
                            .values(mentor_id=None))
            # 2. départ des groupes de mentorat (et des communautés où il figure comme mentor)
            for g in await self.list_groups(session=s, limit=None, user_ids=[user_id]):
                if not g.is_community:
                    await self._remove_member(g, user_id, s)
                elif g.mentor_id == user_id:
                    await self._update_object(g, session=s, mentor_id=None)
            # 3. départ des conversations
            for c in await self.list_conversation(session=s, limit=None, active_for=user_id):
                _, f = await self._leave_conversation(c, user_id, s)
                files += f
            # 4. ses questionnaires passent à l'admin (les résultats sont conservés) ;
            #    ses marqueurs « a répondu » sont effacés (les réponses anonymes restent)
            admin = await self.list_user(acount_type=AcountType.ADMIN, limit=1, session=s)
            if admin:
                await s.execute(sa_update(Questions).where(Questions.owner_id == user_id)
                                .values(owner_id=admin[0].id))
            await s.execute(sa_delete(QuestionParticipant).where(QuestionParticipant.user_id == user_id))
            # 5. anonymisation
            if target.profile_path and target.profile_path != DEFAULT_PROFILE:
                files.append(("profile_img", target.profile_path))
            db_user = await s.get(KplonmiUser, user_id)
            for k, v in {
                "nom": "Utilisateur", "prenom": "supprimé",
                "username": f"deleted_{user_id}", "email": f"deleted_{user_id}@deleted.invalid",
                "telephone": f"deleted_{user_id}", "profile_path": None,
                "password_hash": None, "secret_hash": None, "secret_hash2": None,
                "secret_question": None, "secret_question2": None, "plan": None,
                "is_deleted": True, "updated_at": utcnow(),
            }.items():
                setattr(db_user, k, v)
            await s.flush()
            if not external:
                await s.commit()
            return files

    # =============================================================================
    #     Maintenance (appelée par PeriodicTasks)
    # =============================================================================

    async def list_referenced_files(self, session=None) -> dict[str, set[str]]:
        """Noms de fichiers encore référencés en base, par type (clés : celles de _FILE_DIRS)."""
        async with self._use_session(session) as s:
            async def names(stmt):
                return {r[0] for r in (await s.execute(stmt)).all() if r[0]}
            return {
                "conv_group_doc": await names(select(Message.path).where(Message.path != None)),   # noqa: E711
                "group_hub": await names(select(HubDoc.path).where(HubDoc.source == HubDocSource.GROUP)),
                "public_hub": await names(select(HubDoc.path).where(HubDoc.source == HubDocSource.PUBLIC)),
                "profile_img": await names(select(KplonmiUser.profile_path)),
            }

    async def purge_deleted_users(self) -> int:
        """Supprime pour de bon les comptes anonymisés que plus aucune ligne ne référence.

        Les clés étrangères décident : un compte encore référencé (message dans un groupe qui existe
        toujours, document, conversation...) lève ObjectInUseError et est simplement conservé.
        """
        removed = 0
        for u in await self.list_user(limit=None, include_deleted=True, session=None):
            if not u.is_deleted:
                continue
            try:
                if await self._delete_object(u):
                    removed += 1
            except ObjectInUseError:
                continue
        return removed

    async def optimize(self) -> None:
        """Ramène le journal WAL dans la base et met à jour les statistiques (SQLite)."""
        from sqlalchemy import text
        async with self.engine.connect() as conn:
            await conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE)"))
            await conn.execute(text("PRAGMA optimize"))

    # =============================================================================
    #     Recherche, activité et statistiques (profils, dashboard, espace admin)
    # =============================================================================

    async def list_users_by_ids(self, ids, session=None) -> list[KplonmiUser]:
        """Utilisateurs (non supprimés) d'une liste d'ids, en une seule requête."""
        clean = [i for i in dict.fromkeys(ids or []) if isinstance(i, int) and not isinstance(i, bool)]
        if not clean:
            return []
        U = KplonmiUser
        stmt = select(U).where(U.id.in_(clean), U.is_deleted == False)  # noqa: E712
        async with self._use_session(session) as s:
            return list((await s.execute(stmt)).scalars().all())

    async def search_users(
        self, q: str, acount_type: AcountType | None = None, limit: int = 20, session=None,
    ) -> list[KplonmiUser]:
        """Recherche partielle (insensible à la casse) sur le username. 2 caractères minimum."""
        q = (q or "").strip()
        if len(q) < 2:
            return []
        U = KplonmiUser
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        stmt = select(U).where(U.is_deleted == False, U.username.ilike(like, escape="\\"))  # noqa: E712
        if acount_type is not None:
            stmt = stmt.where(U.acount_type == acount_type)
        stmt = stmt.order_by(U.username).limit(max(1, min(int(limit or 20), 50)))
        async with self._use_session(session) as s:
            return list((await s.execute(stmt)).scalars().all())

    async def group_activity(self, group_id: int, since: datetime, session=None) -> dict[int, dict]:
        """Activité par expéditeur dans un groupe : {user_id: {messages_total, messages_recent, last_at}}."""
        async with self._use_session(session) as s:
            base = select(
                Message.sender_id, func.count(Message.id), func.max(Message.created_at)
            ).where(Message.group_id == group_id, Message.sender_id != None).group_by(Message.sender_id)  # noqa: E711
            rows = (await s.execute(base)).all()
            recent = (await s.execute(base.where(Message.created_at >= since))).all()
        out = {r[0]: {"messages_total": r[1], "messages_recent": 0, "last_at": r[2]} for r in rows}
        for r in recent:
            out.setdefault(r[0], {"messages_total": 0, "messages_recent": 0, "last_at": r[2]})["messages_recent"] = r[1]
        return out

    async def global_stats(self, since: datetime, session=None) -> dict:
        """Chiffres de l'espace admin. `since` : début de la fenêtre « récente » (messages, inactivité)."""
        U = KplonmiUser
        async with self._use_session(session) as s:
            async def one(stmt) -> int:
                return int((await s.execute(stmt)).scalar() or 0)

            users = {
                t.value: await one(select(func.count(U.id)).where(U.acount_type == t, U.is_deleted == False))  # noqa: E712
                for t in AcountType
            }
            mentoring = Group.is_community == False  # noqa: E712
            active_senders = select(Message.sender_id).where(
                Message.created_at >= since, Message.sender_id != None   # noqa: E711
            ).distinct()
            inactive: dict[str, list] = {}
            for t in (AcountType.MENTOR, AcountType.MENTORE):
                rows = (await s.execute(
                    select(U).where(U.acount_type == t, U.is_deleted == False, ~U.id.in_(active_senders))  # noqa: E712
                    .order_by(U.username).limit(100)
                )).scalars().all()
                inactive[t.value] = list(rows)
            return {
                "users": users,
                "groups": {
                    "mentoring": await one(select(func.count(Group.id)).where(mentoring)),
                    "communities": await one(select(func.count(Group.id)).where(Group.is_community == True)),  # noqa: E712
                    "without_mentor": await one(select(func.count(Group.id)).where(mentoring, Group.mentor_id == None)),  # noqa: E711
                    "full": await one(select(func.count(Group.id)).where(mentoring, Group.is_full == True)),  # noqa: E712
                    "below_min": await one(select(func.count(Group.id)).where(mentoring, Group.n_member < MIN_GROUP_SIZE)),
                },
                "messages": {
                    "total": await one(select(func.count(Message.id))),
                    "recent": await one(select(func.count(Message.id)).where(Message.created_at >= since)),
                    "files": await one(select(func.count(Message.id)).where(Message.is_file == True)),  # noqa: E712
                },
                "conversations": await one(select(func.count(Conversation.id))),
                "hub": {
                    "public": await one(select(func.count(HubDoc.id)).where(HubDoc.source == HubDocSource.PUBLIC)),
                    "group": await one(select(func.count(HubDoc.id)).where(HubDoc.source == HubDocSource.GROUP)),
                },
                "questions": {
                    "total": await one(select(func.count(Questions.id))),
                    "open": await one(select(func.count(Questions.id)).where(Questions.is_open == True)),  # noqa: E712
                    "responses": await one(select(func.count(Responses.id))),
                },
                "inactive": inactive,
            }

    # =============================================================================
    #     Fichiers : à qui appartient un fichier stocké ? (contrôle d'accès du téléchargement)
    # =============================================================================

    async def find_message_by_path(self, name: str, session=None) -> Message | None:
        """Le message de conversation/groupe qui porte ce fichier (None si orphelin)."""
        async with self._use_session(session) as s:
            res = await s.execute(select(Message).where(Message.path == name).limit(1))
            return res.scalars().first()

    async def find_hub_doc_by_path(
        self, name: str, source: HubDocSource | None = None, session=None,
    ) -> HubDoc | None:
        """Le document de hub qui porte ce fichier (None si orphelin)."""
        stmt = select(HubDoc).where(HubDoc.path == name)
        if source is not None:
            stmt = stmt.where(HubDoc.source == source)
        async with self._use_session(session) as s:
            res = await s.execute(stmt.limit(1))
            return res.scalars().first()

