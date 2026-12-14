#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 08:44:47 2026

@author: hounsousamuel
"""

"""
Router principal : routes à protéger (une dépendance d'auth sera ajoutée sur ce router).

Les erreurs nommées de la DB (DBError) sont traduites en HTTPException
(404 introuvable, 403 accès refusé, 409 conflit, 422 données invalides).
"""

import os
import json
from uuid import uuid4
from fastapi import APIRouter, Request, status, HTTPException, File, UploadFile, Form, Depends
from fastapi.responses import StreamingResponse, FileResponse
from kplonmi.utils.limiter import limiter
from kplonmi.configs.config import (
    LIMITE, CONV_GROUP_DIR, GROUP_HUB_DIR, PUBLIC_DIR, PROFILE_DIR, MAX_GROUP,
    MIN_RESPONSES_FOR_RESULTS,
)
from kplonmi.utils.server_error import _server_error as server_error
from kplonmi.utils.http_errors import db_error_to_http
from kplonmi.api.models.model import (
    UploadConvGroupDocs, UploadPublicGroupHub, DowloadFileData, GetGroupData,
    D_FOR_MAPPING, GetUserData, ListUsersData, ListGroupsData, ListAvailableMentorsData,
    ListGroupsWithoutMentorData, CreateGroupData, AddToGroupData, AddMentorData,
    RemoveFromGroupData, MoveUserData, GetConversationData, ListConversationsData,
    CreateConversationData, GetMessageData, ListMessagesData, GetHubDocData,
    ListHubDocsData, CreateHubDocData
)
from kplonmi.api.models.chat_model import (
    ListUserConversationsData, LeaveConversationData, LeaveGroupData, RenameGroupData, JoinGroupData,
    DeleteGroupData, DeleteHubDocData, DeleteAccountData,
)
from kplonmi.api.models.qr_model import (
    CreateQuestionData, GetQuestionData, ListQuestionsData, CloseQuestionData,
    DeleteQuestionData, SubmitResponseData, HasRespondedData, QuestionResultsData,
)
from kplonmi.managers.models import MessageSource, HubDocSource, AcountType
from kplonmi.utils.models_utils import (
    dump_user, dump_conversation, dump_group,
    dump_hub_doc, dump_message, dump_question,
)
from kplonmi.utils.qr_utils import parse_questionnaire, validate_answers, aggregate
from kplonmi.api.state import get_db_manager, get_ws_manager
from kplonmi.api.current_user import get_current_user
from kplonmi.managers.models import KplonmiUser
from kplonmi.api.ws_manager import (
    deliver_conv_message, deliver_group_message, notify_mentor_joined,
)
from kplonmi.utils.upload_file import save_file
from kplonmi.utils.media_utils import sniff_image
from kplonmi.configs.config import UPLOAD_MAX_BYTES, UPLOAD_MAX_FILES
from kplonmi.managers.db_errors import (
    DBError, NotEnoughResponsesError, AdminOnlyError, AccessDeniedError, NotOwnerError,
    QuestionNotFoundError, StateConflictError, InvalidHubDocError,
)

router = APIRouter()


# ----------------------------- droits -----------------------------------------------

def _is_admin(me) -> bool:
    return me.acount_type == AcountType.ADMIN


def _require_admin(me) -> None:
    if not _is_admin(me):
        raise AdminOnlyError()


def _dump_user_for(me, user) -> dict:
    """Identité complète (nom, prénom, email, téléphone) : l'intéressé et l'admin seulement.
    Les autres ne voient que le username et la photo (anonymat) : nom/prénom étaient visibles avant."""
    if me.id == user.id or _is_admin(me):
        return dump_user(user)
    return dump_user(user, excludes=["email", "telephone", "nom", "prenom"])


async def _require_hub_publish(db_m, me, public: bool, group_id: int | None) -> None:
    """Publier dans un hub : le hub PUBLIC est ouvert à tout connecté ; le hub d'un GROUPE aux membres
    du groupe et à l'admin ; celui d'une COMMUNAUTÉ à tous les membres de son rôle (+ admin)."""
    if public:
        return
    if group_id is None:
        raise InvalidHubDocError("group_id est requis pour le hub d'un groupe.")
    await db_m.get_group_for_user(group_id, me.id)     # membre / rôle de la communauté / admin


async def _require_question_read(db_m, me, q) -> None:
    """Lire un questionnaire : public = tout le monde ; ciblé sur un groupe = les membres de ce groupe,
    son auteur et l'admin."""
    if _is_admin(me) or q.owner_id == me.id or q.group_id is None:
        return
    await db_m.get_group_for_user(q.group_id, me.id)


async def _require_file_access(db_m, me, kind: str, name: str) -> None:
    """Qui peut télécharger un fichier : profil et hub public = tout connecté ;
    hub de groupe = membres du groupe et admin ; fichier de discussion = membres du groupe (+ admin),
    ou, pour une conversation privée, UNIQUEMENT les deux participants."""
    if kind in ("profile_img", "public_hub"):
        return
    if kind == "group_hub":
        doc = await db_m.find_hub_doc_by_path(name, HubDocSource.GROUP)
        if doc is None or doc.group_id is None:
            if _is_admin(me):
                return
            raise AccessDeniedError("Fichier non accessible.")
        await db_m.get_group_for_user(doc.group_id, me.id)
        return
    if kind == "conv_group_doc":
        msg = await db_m.find_message_by_path(name)
        if msg is None:
            if _is_admin(me):
                return
            raise AccessDeniedError("Fichier non accessible.")
        if msg.group_id is not None:
            await db_m.get_group_for_user(msg.group_id, me.id)
        else:
            await db_m.get_conversation_for_user(msg.conversation_id, me.id)
        return
    raise AccessDeniedError("Fichier non accessible.")


async def _require_question_owner(db_m, me, question_id: int) -> None:
    qs = await db_m.list_questions(ids=[question_id], limit=1)
    if not qs:
        raise QuestionNotFoundError(f"Questionnaire introuvable (id={question_id}).")
    if qs[0].owner_id != me.id and not _is_admin(me):
        raise NotOwnerError()



# =============================================================================
# Uploads
# =============================================================================

@router.post("/uploads/conv_group_docs")
@limiter.limit(f"{LIMITE}/minute")
async def upload_conv_group_docs(
    request: Request,
    file: list[UploadFile] = File(...),
    json_data: str = Form(...),
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        try:
            data: UploadConvGroupDocs = UploadConvGroupDocs.model_validate(json.loads(json_data))
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Entrée invalide"},
            )

        db_m = await get_db_manager()
        if not _is_admin(me):
            if data.for_group:
                await db_m.get_group_for_user(data.id, me.id)
            else:
                await db_m.get_conversation_for_user(data.id, me.id)
        if (len(await db_m.list_conversation(ids=[data.id])) == 0
                and len(await db_m.list_groups(ids=[data.id])) == 0):
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Id invalide"},
            )

        if len(file) > UPLOAD_MAX_FILES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"message": f"Trop de fichiers (max {UPLOAD_MAX_FILES} par envoi)."},
            )

        names: dict = {}
        success = True
        saved = []
        created_msgs = []
        try:
            async with db_m.get_session() as sess:
                for f in file:
                    fid = str(uuid4())
                    try:
                        filename, name = await save_file(f, CONV_GROUP_DIR, max_bytes=UPLOAD_MAX_BYTES)
                        kwargs = {
                            "is_file": True, "path": name, "content": "",
                            "sender_id": me.id,
                            "receiver_id": json.dumps(data.receiver_id),
                            "source": MessageSource.GROUP if data.for_group else MessageSource.USER,
                        }
                        if data.for_group:
                            kwargs["group_id"] = data.id
                        else:
                            kwargs["conversation_id"] = data.id
                        created_msgs.append(await db_m.create_message(session=sess, **kwargs))
                        names[fid] = {
                            "original_name": f.filename,
                            "name": name, "success": True,
                        }
                        saved.append(filename)
                    except Exception:
                        names[fid] = {
                            "original_name": f.filename,
                            "name": None, "success": False,
                        }
                        success = False
                if success:
                    await sess.commit()
                else:
                    await sess.rollback()
                    for f in saved:
                        try:
                            os.unlink(f)
                        except Exception:
                            pass
        except Exception:
            success = False

        # Temps réel : les connectés reçoivent le fichier (l'enregistrement est déjà fait).
        # Au mieux : un échec ici n'annule rien, le frontend rattrape via /message/list (after_id).
        if success and created_msgs:
            try:
                wsm = get_ws_manager()
                if data.for_group:
                    group = (await db_m.list_groups(ids=[data.id], limit=1))[0]
                    for m in created_msgs:
                        await deliver_group_message(db_m, wsm, group, m)
                else:
                    conv = (await db_m.list_conversation(ids=[data.id], limit=1))[0]
                    for m in created_msgs:
                        await deliver_conv_message(wsm, conv, m)
            except Exception as e:
                print(f"   ⚠️  diffusion WS du fichier impossible: {type(e).__name__}: {e}")

        return {"success": success, "names": names}

    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)

@router.post("/uploads/public_group_docs_hub")
@limiter.limit(f"{LIMITE}/minute")
async def upload_public_groups_docs(
    request: Request,
    file: list[UploadFile] = File(...),
    json_data: str = Form(...),
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        try:
            data: UploadPublicGroupHub = UploadPublicGroupHub.model_validate(json.loads(json_data))
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Entrée invalide"},
            )

        db_m = await get_db_manager()
        if len(await db_m.list_user(id=me.id)) == 0:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Id invalide"},
            )
        if not data.public:
            if data.group_id is None:
                raise HTTPException(
                    status_code=status.HTTP_406_NOT_ACCEPTABLE,
                    detail={"message": "Des infos manquent"},
                )
            if len(await db_m.list_groups(ids=[data.group_id])) == 0:
                raise HTTPException(
                    status_code=status.HTTP_406_NOT_ACCEPTABLE,
                    detail={"message": "Id invalide"},
                )
        await _require_hub_publish(db_m, me, data.public, data.group_id)

        if len(file) > UPLOAD_MAX_FILES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"message": f"Trop de fichiers (max {UPLOAD_MAX_FILES} par envoi)."},
            )

        names: dict = {}
        success = True
        saved = []
        try:
            async with db_m.get_session() as sess:
                for f in file:
                    fid = str(uuid4())
                    try:
                        filename, name = await save_file(
                            f, PUBLIC_DIR if data.public else GROUP_HUB_DIR, max_bytes=UPLOAD_MAX_BYTES,
                        )
                        kwargs = {
                            "path": name,
                            "sender_id": me.id,
                            "source": HubDocSource.PUBLIC if data.public else HubDocSource.GROUP,
                        }
                        if not data.public:
                            kwargs["group_id"] = data.group_id
                        await db_m.create_hub_docs(session=sess, **kwargs)
                        names[fid] = {
                            "original_name": f.filename,
                            "name": name, "success": True,
                        }
                        saved.append(filename)
                    except Exception:
                        names[fid] = {
                            "original_name": f.filename,
                            "name": None, "success": False,
                        }
                        success = False
                if success:
                    await sess.commit()
                else:
                    await sess.rollback()
                    for f in saved:
                        try:
                            os.unlink(f)
                        except Exception:
                            pass
        except Exception:
            success = False

        return {"success": success, "names": names}

    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)
        
# =============================================================================
# Téléchargements
# =============================================================================

def iterfile(path, chunk_size: int = 1024 * 1024):
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            yield chunk
            
@router.post("/download")
@limiter.limit(f"{LIMITE}/minute")
async def download_file(
    request: Request,
    data: DowloadFileData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        file_dir = D_FOR_MAPPING[data.for_]
        data.name = os.path.basename(data.name)
        if not data.name or not os.path.isfile(os.path.join(file_dir, data.name)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Fichier non disponible !"}
            )
        # AJOUT : contrôle d'accès (avant, tout connecté pouvait télécharger n'importe quel fichier connu)
        await _require_file_access(db_m, me, str(data.for_.value), data.name)
        path = os.path.abspath(os.path.join(file_dir, data.name))
        # Jamais de contenu actif servi depuis notre origine : le type vient des OCTETS du fichier
        # (image sûre reconnue) et non de son nom ; tout le reste est « octet-stream », en bac à sable.
        safe_headers = {
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        }
        if not data.download:
            return FileResponse(path, media_type=sniff_image(path), headers=safe_headers)
        else:
            return StreamingResponse(
                iterfile(path),
                media_type="application/octet-stream",
                headers={**safe_headers, "Content-Disposition": f'attachment; filename="{data.name.split("__", 1)[-1] if "__" in data.name else data.name}"'}
            )
    except HTTPException:
        raise
        
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Route utilitaires et de recherches
# =============================================================================

# =============================================================================
# Utilisateurs
# =============================================================================

@router.post("/user/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_user(
    request: Request, data: GetUserData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        users = await db_m.list_user(id=data.user_id, limit=1)
        if not users:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Utilisateur introuvable."},
            )
        return {
            "success": True,
            "data": _dump_user_for(me, users[0]),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/user/list")
@limiter.limit(f"{LIMITE}/minute")
async def list_users(
    request: Request, data: ListUsersData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        kwargs = {"limit": data.limit, "offset": data.offset}
        if data.acount_type is not None: kwargs["acount_type"] = data.acount_type
        if data.username is not None: kwargs["username"] = data.username
        if data.email is not None: kwargs["email"] = data.email
        if data.filiere is not None: kwargs["filiere"] = data.filiere
        if data.mentor_id is not None: kwargs["mentor_id"] = data.mentor_id
        users = await db_m.list_user(**kwargs)
        return {
            "success": True,
            "data": [_dump_user_for(me, u) for u in users],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Groupes — lecture
# =============================================================================

@router.post("/group/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_group(request: Request, data: GetGroupData, me: KplonmiUser = Depends(get_current_user)):
    try:
        db_m = await get_db_manager()
        groups = await db_m.list_groups(ids=[data.group_id], limit=1)
        if not groups:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Groupe introuvable."},
            )
        return {
            "success": True,
            "data": dump_group(groups[0]),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/list")
@limiter.limit(f"{LIMITE}/minute")
async def list_groups(request: Request, data: ListGroupsData, me: KplonmiUser = Depends(get_current_user)):
    try:
        db_m = await get_db_manager()
        kwargs = {"limit": data.limit, "offset": data.offset}
        if data.mentor_id is not None: kwargs["mentor_id"] = data.mentor_id
        if data.name is not None: kwargs["name"] = data.name
        if data.is_community is not None: kwargs["is_community"] = data.is_community
        if data.community_type is not None: kwargs["community_type"] = data.community_type
        if data.is_full is not None: kwargs["is_full"] = data.is_full
        if data.user_id is not None: kwargs["user_ids"] = [data.user_id]
        groups = await db_m.list_groups(**kwargs)
        return {
            "success": True,
            "data": [dump_group(g) for g in groups],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/list_without_mentor")
@limiter.limit(f"{LIMITE}/minute")
async def list_groups_without_mentor(request: Request, data: ListGroupsWithoutMentorData, me: KplonmiUser = Depends(get_current_user)):
    try:
        db_m = await get_db_manager()
        groups = await db_m.list_mentores_groups_without_mentor(
            include_full=data.include_full,
            limit=data.limit,
            offset=data.offset,
        )
        return {
            "success": True,
            "data": [dump_group(g) for g in groups],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/list_available_mentors")
@limiter.limit(f"{LIMITE}/minute")
async def list_available_mentors(request: Request, data: ListAvailableMentorsData, me: KplonmiUser = Depends(get_current_user)):
    try:
        db_m = await get_db_manager()
        results = await db_m.list_available_mentor()
        if results:
            for k, v in results.items():
                if "mentor" in v:
                    results[k]["mentor"] = dump_user(v["mentor"])
        return {
            "success": True,
            "data": results,
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Groupes — création et gestion
# =============================================================================

@router.post("/group/create")
@limiter.limit(f"{LIMITE}/minute")
async def create_group(
    request: Request, data: CreateGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        mentores_id = data.mentores_id
        n_member = 0
        if mentores_id:
            n_member = len(mentores_id)
            try:
                mentores_id = json.dumps(mentores_id)
            except Exception:
                mentores_id = json.dumps([])    
        else:
            mentores_id = json.dumps([])
        
        if n_member > MAX_GROUP:
            return {
                "success": False, "data": None,
                "message": "Entrée invalide !",
            }
        
        group = await db_m.create_group(
            name=db_m.clean_group_name(data.name),     # AJOUT : nom vide ou trop long refusé
            is_community=data.is_community,
            community_type=data.community_type,
            mentor_id=data.mentor_id,
            mentores_id=mentores_id,
            n_member=n_member
        )
        if group is None:
            return {
                "success": False, "data": None,
                "message": "Création impossible.",
            }
        return {
            "success": True,
            "data": dump_group(group),
            "message": "Groupe créé.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/add_users")
@limiter.limit(f"{LIMITE}/minute")
async def add_to_group(
    request: Request, data: AddToGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        ok, added = await db_m.add_to_group(
            id=data.group_id, user_id=data.user_ids,
        )
        if not ok:
            return {
                "success": False, "data": None,
                "message": "Aucun utilisateur ajouté (groupe plein ou users invalides).",
            }
        return {
            "success": True,
            "data": {"added": added},
            "message": f"{len(added)} utilisateur(s) ajouté(s).",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/remove_users")
@limiter.limit(f"{LIMITE}/minute")
async def remove_from_group(
    request: Request, data: RemoveFromGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        ok, removed = await db_m.remove_from_group(
            id=data.group_id,
            user_id=data.user_ids,
            delete_if_empty=data.delete_if_empty,
        )
        if not ok:
            return {
                "success": False, "data": None,
                "message": "Aucun utilisateur retiré.",
            }
        return {
            "success": True,
            "data": {"removed": removed},
            "message": f"{len(removed)} utilisateur(s) retiré(s).",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/move_user")
@limiter.limit(f"{LIMITE}/minute")
async def move_user(
    request: Request, data: MoveUserData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        ok = await db_m.group_move_user(
            user_id=data.user_id,
            from_id=data.from_id,
            to_id=data.to_id,
            delete_source_if_empty=data.delete_source_if_empty,
        )
        if not ok:
            return {
                "success": False, "data": None,
                "message": "Déplacement impossible.",
            }
        return {"success": True, "data": None, "message": "Déplacement effectué."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/add_mentor")
@limiter.limit(f"{LIMITE}/minute")
async def add_mentor_to_group(
    request: Request, data: AddMentorData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        before = await db_m.list_groups(ids=[data.group_id], limit=1)
        was_other = bool(before) and before[0].mentor_id != data.mentor_id
        ok = await db_m.add_mentor_to_group(
            id=data.group_id,
            mentor_id=data.mentor_id,
            replace_mentor=data.replace_mentor,
        )
        if not ok:
            return {
                "success": False, "data": None,
                "message": "Attribution impossible (groupe déjà pris ou mentor invalide).",
            }
        if was_other:
            await _announce_mentor(db_m, data.group_id, data.mentor_id)
        return {"success": True, "data": None, "message": "Mentor attribué."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Conversations
# =============================================================================

@router.post("/conv/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_conversation(
    request: Request, data: GetConversationData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        await db_m.get_conversation_for_user(data.conv_id, me.id)
        convs = await db_m.list_conversation(ids=[data.conv_id], limit=1)
        if not convs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Conversation introuvable."},
            )
        return {
            "success": True,
            "data": dump_conversation(convs[0]),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# Route retirée
#@router.post("/conv/list")
#@limiter.limit(f"{LIMITE}/minute")
async def list_conversations(
    request: Request, data: ListConversationsData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        _require_admin(me)
        db_m = await get_db_manager()
        kwargs = {"limit": data.limit, "offset": data.offset}
        if data.sender_id is not None: kwargs["sender_ids"] = [data.sender_id]
        if data.receiver_id is not None: kwargs["receiver_ids"] = [data.receiver_id]
        convs = await db_m.list_conversation(**kwargs)
        return {
            "success": True,
            "data": [dump_conversation(c) for c in convs],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/conv/create")
@limiter.limit(f"{LIMITE}/minute")
async def create_conversation(
    request: Request, data: CreateConversationData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        if not await db_m.list_user(id=me.id, limit=1):
            return {"success": False, "data": None, "message": "Sender introuvable."}
        if not await db_m.list_user(id=data.receiver_id, limit=1):
            return {"success": False, "data": None, "message": "Receiver introuvable."}
        existing = await db_m.find_conversation_between(me.id, data.receiver_id)
        if existing is not None:
            return {
                "success": True,
                "data": dump_conversation(existing),
                "message": "Conversation existante.",
            }
        conv = await db_m.create_conversation(
            sender_id=me.id,
            receiver_id=data.receiver_id,
        )
        if conv is None:
            return {"success": False, "data": None, "message": "Création impossible."}
        return {
            "success": True,
            "data": dump_conversation(conv),
            "message": "Conversation créée.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Messages
# =============================================================================

@router.post("/message/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_message(
    request: Request, data: GetMessageData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        msgs = await db_m.list_messages(ids=[data.message_id], limit=1)
        if not msgs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Message introuvable."},
            )
        if msgs[0].conversation_id is not None:
            await db_m.get_conversation_for_user(msgs[0].conversation_id, me.id)
        elif msgs[0].group_id is not None:
            await db_m.get_group_for_user(msgs[0].group_id, me.id)
        return {
            "success": True,
            "data": dump_message(msgs[0]),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/message/list")
@limiter.limit(f"{LIMITE}/minute")
async def list_messages(
    request: Request, data: ListMessagesData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        if data.conversation_id is not None:
            await db_m.get_conversation_for_user(data.conversation_id, me.id)
        elif data.group_id is not None:
            await db_m.get_group_for_user(data.group_id, me.id)
        else:
            raise AccessDeniedError("Précisez conversation_id ou group_id.")
        kwargs = {
            "limit": data.limit,
            "offset": data.offset,
            "is_file_only": data.is_file_only,
        }
        if data.conversation_id is not None: kwargs["conversation_ids"] = [data.conversation_id]
        if data.group_id is not None: kwargs["group_ids"] = [data.group_id]
        if data.sender_id is not None: kwargs["sender_ids"] = [data.sender_id]
        if data.source is not None: kwargs["source"] = data.source
        if data.after_id is not None: kwargs["after_id"] = data.after_id
        msgs = await db_m.list_messages(**kwargs)
        return {
            "success": True,
            "data": [dump_message(m) for m in msgs],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Hub docs
# =============================================================================

@router.post("/hub/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_hub_doc(
    request: Request, data: GetHubDocData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        docs = await db_m.list_hub_docs(ids=[data.hub_id], limit=1)
        if not docs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Document introuvable."},
            )
        if docs[0].source == HubDocSource.GROUP and not _is_admin(me):
            await db_m.get_group_for_user(docs[0].group_id, me.id)     # hub de groupe : membres seulement
        return {
            "success": True,
            "data": dump_hub_doc(docs[0]),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/hub/list")
@limiter.limit(f"{LIMITE}/minute")
async def list_hub_docs(
    request: Request, data: ListHubDocsData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        kwargs = {"limit": data.limit, "offset": data.offset}
        if not _is_admin(me):
            # Hub de groupe : membres seulement. Sans group_id, on ne liste que le hub public.
            if data.group_id is not None:
                await db_m.get_group_for_user(data.group_id, me.id)
            elif data.source != HubDocSource.PUBLIC:
                if data.source is None:
                    data.source = HubDocSource.PUBLIC
                else:
                    raise AccessDeniedError("Précisez group_id pour lister le hub d'un groupe.")
        if data.group_id is not None: kwargs["group_ids"] = [data.group_id]
        if data.sender_id is not None: kwargs["sender_ids"] = [data.sender_id]
        if data.source is not None: kwargs["source"] = data.source
        docs = await db_m.list_hub_docs(**kwargs)
        return {
            "success": True,
            "data": [dump_hub_doc(d) for d in docs],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/hub/create")
@limiter.limit(f"{LIMITE}/minute")
async def create_hub_doc(
    request: Request, data: CreateHubDocData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        public = data.source == HubDocSource.PUBLIC
        await _require_hub_publish(db_m, me, public, data.group_id)
        # AJOUT : `path` vient du client. Il doit être un simple nom de fichier réellement présent dans le
        # bon dossier (public ou hub de groupe) et pas déjà enregistré dans un hub.
        base = os.path.basename(data.path or "")
        folder = PUBLIC_DIR if public else GROUP_HUB_DIR
        if not base or base != data.path or not os.path.isfile(os.path.join(folder, base)):
            raise InvalidHubDocError("Fichier introuvable : envoyez-le d'abord avec /uploads/public_group_docs_hub.")
        if await db_m.find_hub_doc_by_path(base) is not None:
            raise InvalidHubDocError("Ce fichier est déjà enregistré dans un hub.")
        if not await db_m.list_user(id=me.id, limit=1):
            return {"success": False, "data": None, "message": "Sender introuvable."}
        doc = await db_m.create_hub_docs(**{**data.model_dump(), "path": base}, sender_id=me.id)
        if doc is None:
            return {"success": False, "data": None, "message": "Création impossible."}
        return {
            "success": True,
            "data": dump_hub_doc(doc),
            "message": "Document créé.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Mentor : message d'accueil + notification (cahier des charges §3.5)
# =============================================================================

async def _announce_mentor(db_m, group_id: int, mentor_id: int) -> None:
    """Poste le message d'accueil automatique puis notifie les membres connectés.

    Au mieux : le mentor est déjà attribué, un échec ici ne doit pas annuler l'attribution.
    """
    try:
        welcome = await db_m.announce_mentor_arrival(group_id, mentor_id)
        group = (await db_m.list_groups(ids=[group_id], limit=1))[0]
        await notify_mentor_joined(db_m, get_ws_manager(), group, mentor_id, welcome)
    except Exception as e:
        print(f"   ⚠️  annonce du mentor impossible: {type(e).__name__}: {e}")


# =============================================================================
# Conversations d'un utilisateur
# =============================================================================

@router.post("/conv/list_user")
@limiter.limit(f"{LIMITE}/minute")
async def list_user_conversations(
    request: Request, data: ListUserConversationsData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Conversations d'un utilisateur (sender OU receiver), activité récente d'abord."""
    try:
        db_m = await get_db_manager()
        convs = await db_m.list_user_conversations(
            me.id, limit=data.limit, offset=data.offset,
        )
        items = []
        for c in convs:
            d = dump_conversation(c)
            d["peer_id"] = c.receiver_id if c.sender_id == me.id else c.sender_id
            items.append(d)
        return {"success": True, "data": items, "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Questionnaires et réponses (anonymes)
# =============================================================================

@router.post("/question/create")
@limiter.limit(f"{LIMITE}/minute")
async def create_question(
    request: Request, data: CreateQuestionData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        if _is_admin(me):
            pass
        elif me.acount_type == AcountType.MENTOR:
            if data.group_id is None:
                raise AdminOnlyError("Un mentor ne crée un questionnaire que pour son propre groupe.")
            mine = await db_m.list_groups(ids=[data.group_id], limit=1)
            if not mine or mine[0].mentor_id != me.id:
                raise NotOwnerError("Ce groupe n'est pas le vôtre.")
        else:
            raise AdminOnlyError("Seuls l'administrateur et les mentors créent des questionnaires.")
        q = await db_m.create_question(
            owner_id=me.id,
            content=data.questionnaire.model_dump_json(),
            title=data.title,
            group_id=data.group_id,
            period=data.period,
        )
        return {"success": True, "data": dump_question(q), "message": "Questionnaire créé."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/get")
@limiter.limit(f"{LIMITE}/minute")
async def get_question(
    request: Request, data: GetQuestionData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        qs = await db_m.list_questions(ids=[data.question_id], limit=1)
        if not qs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Questionnaire introuvable."},
            )
        await _require_question_read(db_m, me, qs[0])      # AJOUT : public / membres du groupe / auteur / admin
        return {"success": True, "data": dump_question(qs[0]), "message": "OK."}
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/list")
@limiter.limit(f"{LIMITE}/minute")
async def list_questions(
    request: Request, data: ListQuestionsData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        kwargs = {"limit": data.limit, "offset": data.offset}
        if data.owner_id is not None: kwargs["owner_ids"] = [data.owner_id]
        if data.group_id is not None: kwargs["group_ids"] = [data.group_id]
        if data.is_open is not None: kwargs["is_open"] = data.is_open
        if data.period is not None: kwargs["period"] = data.period
        qs = await db_m.list_questions(**kwargs)
        visible = []
        for q in qs:                                       # AJOUT : on ne liste que ce qu'on a le droit de lire
            try:
                await _require_question_read(db_m, me, q)
                visible.append(q)
            except DBError:
                continue
        qs = visible
        return {
            "success": True,
            "data": [dump_question(q, with_content=False) for q in qs],
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/close")
@limiter.limit(f"{LIMITE}/minute")
async def close_question(
    request: Request, data: CloseQuestionData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        await _require_question_owner(db_m, me, data.question_id)
        q = await db_m.close_question(data.question_id)
        return {"success": True, "data": dump_question(q, with_content=False), "message": "Questionnaire clos."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/delete")
@limiter.limit(f"{LIMITE}/minute")
async def delete_question(
    request: Request, data: DeleteQuestionData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        await _require_question_owner(db_m, me, data.question_id)
        qs = await db_m.list_questions(ids=[data.question_id], limit=1)
        if not qs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Questionnaire introuvable."},
            )
        ok = await db_m.delete_question(qs[0])
        if not ok:
            return {"success": False, "data": None, "message": "Suppression impossible."}
        return {"success": True, "data": None, "message": "Questionnaire supprimé."}
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/response/submit")
@limiter.limit(f"{LIMITE}/minute")
async def submit_response(
    request: Request, data: SubmitResponseData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Réponse ANONYME : `respondent_id` n'est jamais stocké avec la réponse."""
    try:
        db_m = await get_db_manager()
        qs = await db_m.list_questions(ids=[data.question_id], limit=1)
        if not qs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Questionnaire introuvable."},
            )
        questionnaire = parse_questionnaire(qs[0].content)
        given = validate_answers(questionnaire, data.answers)
        await db_m.submit_response(
            data.question_id, me.id, json.dumps({"answers": given}),
        )
        return {"success": True, "data": None, "message": "Réponse enregistrée."}
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/has_responded")
@limiter.limit(f"{LIMITE}/minute")
async def has_responded(
    request: Request, data: HasRespondedData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        db_m = await get_db_manager()
        done = await db_m.has_responded(data.question_id, me.id)
        return {"success": True, "data": {"has_responded": done}, "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/results")
@limiter.limit(f"{LIMITE}/minute")
async def question_results(
    request: Request, data: QuestionResultsData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Résultats agrégés. Refusés sous MIN_RESPONSES_FOR_RESULTS réponses (anonymat)."""
    try:
        db_m = await get_db_manager()
        await _require_question_owner(db_m, me, data.question_id)
        qs = await db_m.list_questions(ids=[data.question_id], limit=1)
        if not qs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Questionnaire introuvable."},
            )
        n = await db_m.count_responses(data.question_id)
        if n < MIN_RESPONSES_FOR_RESULTS:
            raise NotEnoughResponsesError(
                f"Résultats disponibles à partir de {MIN_RESPONSES_FOR_RESULTS} réponses "
                f"({n} reçue(s)).",
                n=n, minimum=MIN_RESPONSES_FOR_RESULTS,
            )
        questionnaire = parse_questionnaire(qs[0].content)
        contents = await db_m.list_response_contents(data.question_id)
        return {
            "success": True,
            "data": aggregate(questionnaire, contents),
            "message": "OK.",
        }
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Départs et suppressions (logique temporaire, à valider avec le client)
# =============================================================================

_FILE_DIRS = {
    "conv_group_doc": CONV_GROUP_DIR, "group_hub": GROUP_HUB_DIR,
    "public_hub": PUBLIC_DIR, "profile_img": PROFILE_DIR,
}


def _remove_files(files: list) -> None:
    """Efface les fichiers du disque APRÈS le commit. Au mieux : un échec est loggué, rien n'est annulé."""
    for kind, name in files:
        try:
            path = os.path.join(_FILE_DIRS[kind], os.path.basename(name))   # basename : pas de traversée de dossier
            if os.path.isfile(path):
                os.remove(path)
        except Exception as e:
            print(f"   ⚠️  fichier non supprimé ({kind}/{name}): {type(e).__name__}: {e}")


@router.post("/conv/leave")
@limiter.limit(f"{LIMITE}/minute")
async def leave_conversation(
    request: Request, data: LeaveConversationData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Quitter une conversation : la ferme pour l'autre ; si l'autre est déjà parti, tout est supprimé."""
    try:
        db_m = await get_db_manager()
        purged, files = await db_m.leave_conversation(data.conv_id, me.id)
        _remove_files(files)
        return {"success": True, "data": {"purged": purged},
                "message": "Conversation supprimée." if purged else "Conversation quittée."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/leave")
@limiter.limit(f"{LIMITE}/minute")
async def leave_group(
    request: Request, data: LeaveGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Quitter un groupe de mentorat (pas une communauté)."""
    try:
        db_m = await get_db_manager()
        group = await db_m.leave_group(data.group_id, me.id)
        return {"success": True, "data": dump_group(group), "message": "Groupe quitté."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/delete")
@limiter.limit(f"{LIMITE}/minute")
async def delete_group(
    request: Request, data: DeleteGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Suppression d'un groupe ou d'une communauté : admin uniquement."""
    try:
        db_m = await get_db_manager()
        files = await db_m.delete_group_as(me.id, data.group_id)
        _remove_files(files)
        return {"success": True, "data": None, "message": "Groupe supprimé."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/hub/delete")
@limiter.limit(f"{LIMITE}/minute")
async def delete_hub_doc(
    request: Request, data: DeleteHubDocData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Suppression d'un document du hub : propriétaire ou admin."""
    try:
        db_m = await get_db_manager()
        files = await db_m.delete_hub_doc_as(me.id, data.hub_id)
        _remove_files(files)
        return {"success": True, "data": None, "message": "Document supprimé."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/user/delete")
@limiter.limit(f"{LIMITE}/minute")
async def delete_account(
    request: Request, data: DeleteAccountData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Suppression d'un compte (par lui-même ou l'admin) : anonymisation."""
    try:
        db_m = await get_db_manager()
        files = await db_m.delete_account(me.id, data.user_id if data.user_id is not None else me.id)
        _remove_files(files)
        return {"success": True, "data": None, "message": "Compte supprimé."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Groupes : rejoindre / renommer ; ticket WebSocket
# =============================================================================

@router.post("/group/join")
@limiter.limit(f"{LIMITE}/minute")
async def join_group(
    request: Request, data: JoinGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Rejoindre un groupe pour SOI-MÊME : un bachelier devient membre, un mentor prend un groupe sans mentor."""
    try:
        db_m = await get_db_manager()
        groups = await db_m.list_groups(ids=[data.group_id], limit=1)
        if not groups:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"message": "Groupe introuvable.", "code": "GroupNotFoundError"},
            )
        if me.acount_type == AcountType.MENTOR:
            if not await db_m.add_mentor_to_group(id=data.group_id, mentor_id=me.id):
                raise StateConflictError("Ce groupe a déjà un mentor.")
            await _announce_mentor(db_m, data.group_id, me.id)
        elif me.acount_type == AcountType.MENTORE:
            await db_m.add_to_group(id=data.group_id, user_id=[me.id])
        else:
            raise AccessDeniedError("L'administrateur n'a pas de groupe à rejoindre.")
        group = (await db_m.list_groups(ids=[data.group_id], limit=1))[0]
        return {"success": True, "data": dump_group(group), "message": "Groupe rejoint."}
    except HTTPException:
        raise
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/rename")
@limiter.limit(f"{LIMITE}/minute")
async def rename_group(
    request: Request, data: RenameGroupData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Renommer un groupe : l'administrateur ou le mentor du groupe."""
    try:
        db_m = await get_db_manager()
        group = await db_m.rename_group(me.id, data.group_id, data.name)
        return {"success": True, "data": dump_group(group), "message": "Groupe renommé."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/ws_ticket")
@limiter.limit(f"{LIMITE}/minute")
async def ws_ticket(request: Request, me: KplonmiUser = Depends(get_current_user)):
    """Ticket à usage unique pour ouvrir une WebSocket (le token ne passe jamais dans l'URL)."""
    try:
        from kplonmi.configs.config import WS_TICKET_TTL
        return {
            "success": True,
            "data": {"ticket": get_ws_manager().issue_ticket(me.id), "expires_in": WS_TICKET_TTL},
            "message": "OK.",
        }
    except Exception as e:
        raise server_error(e)
