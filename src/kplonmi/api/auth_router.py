#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 08:44:35 2026

@author: hounsousamuel
"""

"""
Router d'AUTHENTIFICATION : routes publiques (sans dépendance d'auth).

Contient : connexion, création de compte, reset (mot de passe / secrets),
questions secrètes, refresh de token, et l'upload de photo de profil
(nécessaire AVANT d'avoir un compte, donc forcément public).
"""

import os
import json
from fastapi import APIRouter, Request, status, HTTPException, File, UploadFile
from fastapi.responses import FileResponse
from kplonmi.utils.limiter import limiter
from kplonmi.configs.config import (
    LIMITE, NBF, TOKEN_LIFETIME, PROFILE_DIR, DEFAULT_PROFILE, SIGNUP_LIMIT, PUBLIC_UPLOAD_LIMIT,
    TOKEN_REFRESH_GRACE, TOKEN_MAX_SESSION, PASSWORD_MIN_LEN, PROFILE_MAX_BYTES, MAX_GROUP,
    MAX_GROUPS_PER_MENTOR, MIN_RESPONSES_FOR_RESULTS, GROUP_NAME_MAX,
)
from kplonmi.utils.server_error import _server_error as server_error
from kplonmi.api.models.model import (
    CreateAccountData, RefreshTokenData, LoginData, ResetPasswordData,
    ResetSecret1Data, ResetSecret2Data, GetSecretQuestion1, GetSecretQuestion2,
)
from kplonmi.managers.models import CommunityType
from kplonmi.utils.jwt_utils import create_token, verify_token_for_refresh
from kplonmi.api._state import ADMIN_JWT_KEYS, acheck_admin_password
from kplonmi.api.state import get_db_manager
from kplonmi.utils.upload_file import save_file, UploadRejected
from kplonmi.utils.media_utils import sniff_image as _sniff_image
from kplonmi.utils.crypto_utils import acheckpw, ahashpw, hashpw
from kplonmi.managers.models import AcountType
from kplonmi.managers.db_manager import DuplicateObject, AdminAlreadyExists
from kplonmi.managers.db_errors import DBError
from kplonmi.utils.models_utils import dump_group, dump_public_user

router = APIRouter()


def _invalid() -> dict:
    """Retour uniforme pour un échec d'authentification (ne fuit aucune info)."""
    return {
        "success": False,
        "token": None,
        "message": "Identifiants invalides.",
    }


def _missing() -> dict:
    return {
        "success": False,
        "token": None,
        "message": "Des informations requises sont manquantes.",
    }


def _issue_token(username: str, auth_time=None) -> str:
    """
    Crée le token d'accès. `auth_time` = instant du VRAI login : à la connexion on ne le donne pas (= maintenant),
    au refresh on recopie celui de l'ancien token (c'est ce qui plafonne la durée totale d'une session).
    Lève une erreur si le token n'a pas pu être créé (create_token peut renvoyer None) : mieux vaut une
    erreur 500 que « success: True » avec « token: None ».
    """
    token = create_token(
        data={"username": username},
        key=ADMIN_JWT_KEYS, exp=TOKEN_LIFETIME, not_before=NBF,
        **({"auth_time": int(float(auth_time))} if auth_time is not None else {}),
    )
    if not token:
        raise RuntimeError("création du token impossible")
    return token


def password_problem(pw: str | None) -> str | None:
    """Message d'erreur si le mot de passe est refusé (None = accepté)."""
    if not isinstance(pw, str) or len(pw) < PASSWORD_MIN_LEN:
        return f"Le mot de passe doit faire au moins {PASSWORD_MIN_LEN} caractères."
    return None


def _group_public(g, users: dict) -> dict:
    """Groupe tel qu'affiché à l'inscription : places restantes, mentor et membres (profils publics)."""
    try:
        ids = json.loads(g.mentores_id or "[]")
    except Exception:
        ids = []
    d = dump_group(g)
    d["rest"] = max(0, MAX_GROUP - g.n_member)
    d["members"] = [dump_public_user(users[i]) for i in ids if i in users]
    d["mentor"] = dump_public_user(users[g.mentor_id]) if g.mentor_id in users else None
    return d


async def build_signup_options(db_m) -> dict:
    """Ce que l'écran d'inscription affiche : mentors disponibles (avec leurs groupes et membres)
    et groupes sans mentor. Uniquement des profils publics (username, photo, filière, rôle)."""
    groups = await db_m.list_groups(limit=None, is_community=False)
    open_groups = [g for g in groups if not g.is_full]
    ids: set[int] = set()
    for g in open_groups:
        try:
            ids.update(i for i in json.loads(g.mentores_id or "[]") if isinstance(i, int))
        except Exception:
            pass
        if g.mentor_id is not None:
            ids.add(g.mentor_id)
    users = {u.id: u for u in await db_m.list_users_by_ids(list(ids))}

    by_mentor: dict[int, list] = {}
    orphans = []
    for g in open_groups:
        if g.mentor_id is None:
            orphans.append(_group_public(g, users))
        elif g.mentor_id in users:
            by_mentor.setdefault(g.mentor_id, []).append(_group_public(g, users))
    mentors = []
    for mid, gs in by_mentor.items():
        mentors.append({
            "mentor": dump_public_user(users[mid]),
            "mentor_id": mid,
            "groups": gs,
            "rest": sum(g["rest"] for g in gs),
            "size": sum(g["n_member"] for g in gs),
        })
    return {"mentors": mentors, "groups_without_mentor": orphans}


# Hash factice : quand le compte n'existe pas on fait quand même un bcrypt, pour que le temps de
# réponse ne révèle pas si un compte existe (énumération par chronométrage).
_DUMMY_HASH = hashpw("kplonmi-dummy-password")


async def _burn() -> None:
    await acheckpw("kplonmi-dummy-password-x", _DUMMY_HASH)


async def _find_user(db_m, data):
    """Récupère l'unique utilisateur correspondant à (username, tel_or_email)."""
    users = await db_m.list_user(
        username=data.username,
        **({"email": data.tel_or_email} if data.is_mail else {"telephone": data.tel_or_email}),
    )
    return users


# =============================================================================
# Routes API
# =============================================================================

# =============================================================================
# Auth
# =============================================================================

# @router.post("/plan/buy")
# @limiter.limit(f"{LIMITE}/minute")
# async def buy_plan(request: Request, data: BuyPlanData):
#     try:
#         if data.account_type == AcountType.ADMIN:
#             return {
#                 "success": True,
#                 "data": {
#                     "mentor_id": None,
#                     "plan": UsagePlan.PREMIUM,
#                 }
#             }
#         elif data.account_type == AcountType.MENTOR:
#             return {
#                 "success": True,
#                 "data": {
#                     "mentor_id": None,
#                     "plan": data.plan,
#                 }
#             }
        
#         else:
#             db_m = await get_db_manager()
#             mentors = await db_m.list_user(
#                 acount_type=AcountType.MENTORE.value,
#                 limit=None,
#             )
#             if not mentors:
#                 return {
#                     "success": False,
#                     "data": None
#                 }
            
#             group_id = None
#             for mentor in mentors:
#                 m_group_id = mentor.group_id
#                 if not m_group_id:
#                     continue
#                 try:
#                     m_group_id = json.loads(m_group_id)
#                 except Exception:
#                     continue
                
                
#                 # TODO
#             if group_id is None:
#                 return {
#                     "success": False,
#                     "data": None
#                 }
#             return {
#                 "success": True,
#                 "data": {
#                     "mentor_id": None,
#                     "plan": data.plan,
#                     "group_id": group_id
#                 }
#             }
        
#     except HTTPException:
#         raise
#     except Exception as e:
#         raise server_error(e)
        
@router.post("/login")
@limiter.limit(f"{LIMITE}/minute")
async def login(request: Request, data: LoginData):
    try:
        if not data.tel_or_email or not data.password:
            return _missing()

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return _invalid()

        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, connexion refusée."},
            )
        user = users[0]

        if not user.password_hash or not await acheckpw(data.password, user.password_hash):
            return _invalid()

        if user.is_admin():
            if not data.admin_password:
                return _missing()
            if not await acheck_admin_password(data.admin_password):
                return _invalid()

        return {
            "success": True,
            "token": _issue_token(user.username),
            "message": "Connexion réussie.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


@router.post("/create_account")
@limiter.limit(SIGNUP_LIMIT)
async def create_account(request: Request, data: CreateAccountData):
    try:
        db_m = await get_db_manager()

        # Mot de passe et phrases secrètes : jamais vides
        problem = password_problem(data.password)
        if problem:
            return {"success": False, "token": None, "message": problem}
        if not (data.secret or "").strip() or not (data.secret2 or "").strip():
            return {"success": False, "token": None, "message": "Les deux phrases secrètes sont obligatoires."}

        # check admin
        if data.acount_type == AcountType.ADMIN:
            if not data.admin_password:
                return _missing()
            if not await acheck_admin_password(data.admin_password):
                return _invalid()
            if await db_m.admin_exists():
                return _invalid()

        # mentor_id : uniquement pour un mentoré 
        if data.acount_type == AcountType.MENTORE and data.mentor_id is not None:
            mentors = await db_m.list_user(
                acount_type=AcountType.MENTOR, id=data.mentor_id, limit=1
            )
            if not mentors:
                return {
                    "success": False, "token": None,
                    "message": "Mentor introuvable.",
                }
        else:
            if data.mentor_id is not None:
                return {
                    "success": False, "token": None,
                    "message": "Un mentor ne peut pas avoir de mentor_id.",
                }
            data.mentor_id = None

        # Profile path
        if data.profile_path is not None:
            data.profile_path = os.path.basename(data.profile_path)
            if not os.path.isfile(os.path.join(PROFILE_DIR, data.profile_path)):
                return _invalid()
        else:
            data.profile_path = DEFAULT_PROFILE

        # Unicité
        if not data.email or await db_m.email_exists(data.email):
            return _invalid()
        if not data.username or await db_m.username_exists(data.username):
            return _invalid()
        if not data.telephone or await db_m.telephone_exists(data.telephone):
            return _invalid()

        # Nom du groupe à créer (si l'utilisateur n'a trouvé aucun groupe qui lui convient)
        new_group_name = None
        if data.new_group_name is not None and data.acount_type != AcountType.ADMIN:
            try:
                new_group_name = db_m.clean_group_name(data.new_group_name)
            except DBError as e:
                return {"success": False, "token": None, "message": e.user_message, "code": e.code}

            # Le client dit « aucun groupe ne me convient » : on recalcule ce qu'il a dû afficher.
            # Bachelier : les mentors disponibles (dict {mentor_id: infos}), sinon les groupes sans mentor.
            # Mentor : les groupes sans mentor.
            orphans = await db_m.list_mentores_groups_without_mentor()        # list[Group]
            mentors = (await db_m.list_available_mentor() or {}) if data.acount_type == AcountType.MENTORE else {}
            if mentors or orphans:
                safe_mentors = {
                    k: {**{kk: vv for kk, vv in v.items() if kk != "mentor"},
                        "mentor": dump_public_user(v["mentor"]) if v.get("mentor") is not None else None}
                    for k, v in mentors.items()
                }
                return {
                    "success": False, "token": None, "code": "GroupsAvailable",
                    "message": "Des groupes sont disponibles : choisissez-en un.",
                    "mentors": safe_mentors,
                    "groups": [dump_group(g) for g in orphans],
                }

        # Groupes : vérification + ajout des communautés
        group_id = list(data.group_id) if data.group_id else []
        if group_id:
            for gid in group_id:
                groups = await db_m.list_groups(limit=None, ids=[gid])
                if not groups:
                    return {
                        **_invalid(),
                        "message": f"Groupe inexistant (id={gid}).",
                    }
                if data.acount_type == AcountType.MENTOR and groups[0].mentor_id is not None:
                    return {
                        "success": False, "token": None,
                        "message": f"Le groupe {gid} a déjà un mentor.",
                    }

            community_type = None
            if data.acount_type == AcountType.MENTOR:
                community_type = CommunityType.MENTORS
            elif data.acount_type == AcountType.MENTORE:
                community_type = CommunityType.MENTORES

            if community_type:
                community = await db_m.list_groups(
                    limit=None, offset=None,
                    is_community=True, community_type=community_type,
                )
                if community:
                    for com in community:
                        if com.id not in group_id:
                            group_id.append(com.id)

        # Création atomique
        user_type = (
            "admin" if data.acount_type == AcountType.ADMIN
            else "mentor" if data.acount_type == AcountType.MENTOR
            else "mentore"
        )
        d = dict(data.model_dump(exclude=[
            "password", "secret", "secret2", "admin_password", "group_id", "new_group_name",
        ]))
        d.update(dict(
            password_hash=(await ahashpw(data.password)).decode(),
            secret_hash=(await ahashpw(data.secret)).decode(),
            secret_question=data.secret_question,
            secret_hash2=(await ahashpw(data.secret2)).decode(),
            secret_question2=data.secret_question2,
        ))
        d["profile_path"] = data.profile_path

        try:
            async with db_m.get_session() as sess:
                user = await db_m.create_user(user_type, session=sess, **d)
                if user is None:
                    await sess.rollback()
                    return {
                        "success": False, "token": None,
                        "message": "Création impossible.",
                    }

                if data.acount_type == AcountType.MENTORE:
                    for gid in group_id:
                        ok, _ = await db_m.add_to_group(
                            id=gid, user_id=[user.id], session=sess,
                        )
                        if not ok:
                            await sess.rollback()
                            return {
                                "success": False, "token": None,
                                "message": f"Le groupe {gid} est indisponible.",
                            }
                    if new_group_name:      # aucun groupe choisi : le serveur le crée, le bachelier en est le 1er membre
                        created = await db_m.create_group(
                            session=sess, name=new_group_name,
                            mentores_id=json.dumps([user.id]), n_member=1,
                        )
                        if created is None:
                            await sess.rollback()
                            return {"success": False, "token": None, "message": "Création du groupe impossible."}
                elif data.acount_type == AcountType.MENTOR:
                    for gid in group_id:
                        ok = await db_m.add_mentor_to_group(
                            id=gid, mentor_id=user.id, session=sess,
                        )
                        if not ok:
                            await sess.rollback()
                            return {
                                "success": False, "token": None,
                                "message": f"Le groupe {gid} n'est plus disponible.",
                            }
                    if new_group_name:      # le mentor n'a pas choisi de groupe : un groupe d'attente lui est créé
                        created = await db_m.create_group(
                            session=sess, name=new_group_name, mentor_id=user.id,
                            mentores_id=json.dumps([]), n_member=0,
                        )
                        if created is None:
                            await sess.rollback()
                            return {"success": False, "token": None, "message": "Création du groupe impossible."}

                await sess.commit()

        except (DuplicateObject, AdminAlreadyExists):
            return {
                "success": False, "token": None,
                "message": "Un compte avec ces identifiants existe déjà.",
            }
        except DBError as e:
            return {
                "success": False, "token": None,
                "message": e.user_message, "code": e.code,
            }

        return {
            "success": True,
            "token": _issue_token(user.username),
            "message": "Compte créé.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)
   
    
# =============================================================================
# RESET
# =============================================================================

@router.post("/reset-password")
@limiter.limit(f"{LIMITE}/minute")
async def _reset_password(request: Request, data: ResetPasswordData):
    try:
        if not (data.tel_or_email and data.new_password and data.secret1 and data.secret2):
            return _missing()

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return _invalid()
        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, opération refusée."},
            )
        user = users[0]

        if not user.secret_hash or not await acheckpw(data.secret1, user.secret_hash):
            return _invalid()
        if not user.secret_hash2 or not await acheckpw(data.secret2, user.secret_hash2):
            return _invalid()

        problem = password_problem(data.new_password)
        if problem:
            return {"success": False, "token": None, "message": problem}

        ok = await db_m.update_user(user, password_hash=(await ahashpw(data.new_password)).decode())
        if not ok:
            return {
                "success": False,
                "token": None,
                "message": "Mise à jour impossible.",
            }

        return {
            "success": True,
            "token": _issue_token(user.username),
            "message": "Mise à jour effectuée.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


@router.post("/reset-secret1")
@limiter.limit(f"{LIMITE}/minute")
async def _reset_secret1(request: Request, data: ResetSecret1Data):
    try:
        if not (data.tel_or_email and data.new_secret1 and data.password and data.secret2):
            return _missing()

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return _invalid()
        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, opération refusée."},
            )
        user = users[0]

        if not user.password_hash or not await acheckpw(data.password, user.password_hash):
            return _invalid()
        if not user.secret_hash2 or not await acheckpw(data.secret2, user.secret_hash2):
            return _invalid()

        ok = await db_m.update_user(user, secret_hash=(await ahashpw(data.new_secret1)).decode())
        if not ok:
            return {
                "success": False,
                "token": None,
                "message": "Mise à jour impossible.",
            }

        return {
            "success": True,
            "token": _issue_token(user.username),
            "message": "Mise à jour effectuée.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


@router.post("/reset-secret2")
@limiter.limit(f"{LIMITE}/minute")
async def _reset_secret2(request: Request, data: ResetSecret2Data):
    try:
        if not (data.tel_or_email and data.new_secret2 and data.password and data.secret1):
            return _missing()

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return _invalid()
        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, opération refusée."},
            )
        user = users[0]

        if not user.password_hash or not await acheckpw(data.password, user.password_hash):
            return _invalid()
        if not user.secret_hash or not await acheckpw(data.secret1, user.secret_hash):
            return _invalid()

        ok = await db_m.update_user(user, secret_hash2=(await ahashpw(data.new_secret2)).decode())
        if not ok:
            return {
                "success": False,
                "token": None,
                "message": "Mise à jour impossible.",
            }

        return {
            "success": True,
            "token": _issue_token(user.username),
            "message": "Mise à jour effectuée.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


@router.post("/get_secret_question1")
@limiter.limit(f"{LIMITE}/minute")
async def _get_secret_question1(request: Request, data: GetSecretQuestion1):
    try:
        if not (data.tel_or_email and data.secret1 and data.password):
            return {**_missing(), "data": None}

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return {**_invalid(), "data": None}
        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, opération refusée."},
            )
        user = users[0]

        if not user.password_hash or not await acheckpw(data.password, user.password_hash):
            return {**_invalid(), "data": None}
        if not user.secret_hash or not await acheckpw(data.secret1, user.secret_hash):
            return {**_invalid(), "data": None}

        return {
            "success": True,
            "data": user.secret_question,
            "message": "OK.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


@router.post("/get_secret_question2")
@limiter.limit(f"{LIMITE}/minute")
async def _get_secret_question2(request: Request, data: GetSecretQuestion2):
    try:
        if not (data.tel_or_email and data.secret2 and data.password):
            return {**_missing(), "data": None}

        db_m = await get_db_manager()
        users = await _find_user(db_m, data)
        if not len(users):
            await _burn()
            return {**_invalid(), "data": None}
        if len(users) > 1:
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Compte ambigu, opération refusée."},
            )
        user = users[0]

        if not user.password_hash or not await acheckpw(data.password, user.password_hash):
            return {**_invalid(), "data": None}
        if not user.secret_hash2 or not await acheckpw(data.secret2, user.secret_hash2):
            return {**_invalid(), "data": None}

        return {
            "success": True,
            "data": user.secret_question2,
            "message": "OK.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


# =============================================================================
# TOKENS
# =============================================================================

@router.post("/token/refresh")
@limiter.limit(f"{LIMITE}/minute")
async def refresh_token(request: Request, data: RefreshTokenData):
    """
    Renouvelle le token (même logique que le refresh d'Obsidian : modules_utils/jwt_utils.py).

    Le token présenté doit avoir une signature valide ET :
      - être valide, ou expiré depuis au plus TOKEN_REFRESH_GRACE secondes (sinon 401 TOKEN_EXPIRED) ;
      - venir d'une connexion de moins de TOKEN_MAX_SESSION secondes (sinon 401 SESSION_TOO_OLD).
    `auth_time` (l'instant du vrai login) est recopié dans le nouveau token : une chaîne de refresh ne peut donc
    jamais dépasser TOKEN_MAX_SESSION, même avec un token volé. Le nom d'utilisateur vient du token signé,
    jamais du client.
    """
    try:
        claims = verify_token_for_refresh(data.token, ADMIN_JWT_KEYS, TOKEN_REFRESH_GRACE, TOKEN_MAX_SESSION)
        username = claims["sub"]

        db_m = await get_db_manager()
        users = await db_m.list_user(username=username)     # le compte existe-t-il encore ? (supprimé = plus de refresh)
        if not len(users):
            await _burn()
            raise HTTPException(
                status_code=status.HTTP_406_NOT_ACCEPTABLE,
                detail={"message": "Token non valide."},
            )

        return {
            "success": True,
            "username": username,
            "token": _issue_token(username, auth_time=claims.get("auth_time", claims.get("iat"))),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Photo de profil (publique : utilisée à l'inscription)
# =============================================================================

@router.post("/uploads/profile_img")
@limiter.limit(PUBLIC_UPLOAD_LIMIT)
async def upload_profile_img(request: Request, file: UploadFile = File(...)):
    try:
        if not (file.content_type or "").startswith("image/"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={"message": "La photo de profil doit être une image."},
            )
        if file.size is not None and file.size > PROFILE_MAX_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"message": f"Image trop lourde (max {PROFILE_MAX_BYTES // (1024 * 1024)} Mo)."},
            )
        try:
            path, name = await save_file(file, PROFILE_DIR, max_bytes=PROFILE_MAX_BYTES)   # taille comptée pendant la copie
        except UploadRejected as e:
            raise HTTPException(status_code=e.status_code, detail={"message": str(e)})
        if _sniff_image(path) == "application/octet-stream":   # le type annoncé par le client ne suffit pas
            try:
                os.unlink(path)
            except OSError:
                pass
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={"message": "Le fichier n'est pas une image valide (JPEG, PNG, GIF ou WebP)."},
            )
        return {"success": True, "name": name}
    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Routes publiques utiles au frontend (avant connexion)
# =============================================================================

@router.get("/status")
@limiter.limit(f"{LIMITE}/minute")
async def api_status(request: Request):
    """Infos publiques : un admin existe-t-il déjà ? (la page « créer l'admin » se cache sinon)."""
    try:
        db_m = await get_db_manager()
        return {
            "success": True,
            "data": {
                "admin_exists": await db_m.admin_exists(),
                "max_group": MAX_GROUP,
                "max_groups_per_mentor": MAX_GROUPS_PER_MENTOR,
                "group_name_max": GROUP_NAME_MAX,
                "password_min_len": PASSWORD_MIN_LEN,
                "min_responses_for_results": MIN_RESPONSES_FOR_RESULTS,
                "token_lifetime": TOKEN_LIFETIME,
            },
        }
    except Exception as e:
        raise server_error(e)


@router.post("/signup_options")
@limiter.limit(f"{LIMITE}/minute")
async def signup_options(request: Request):
    """Mentors disponibles (avec groupes et membres) et groupes sans mentor, pour la page d'inscription.

    Avant : `/core/group/list_available_mentors` exigeait un token, donc l'inscription (sans compte,
    donc sans token) ne pouvait pas afficher les choix. Profils publics uniquement."""
    try:
        db_m = await get_db_manager()
        return {"success": True, "data": await build_signup_options(db_m), "message": "OK."}
    except DBError as e:
        return {"success": False, "data": None, "message": e.user_message, "code": e.code}
    except Exception as e:
        raise server_error(e)


@router.get("/avatar/{name}")
@limiter.limit("300/minute")
async def avatar(request: Request, name: str):
    """Photo de profil, publique (utilisable dans <img src>, mise en cache par le navigateur).
    Un nom inconnu renvoie la photo par défaut."""
    try:
        base = os.path.basename(name)
        path = os.path.join(PROFILE_DIR, base)
        if not base or not os.path.isfile(path):
            path = os.path.join(PROFILE_DIR, DEFAULT_PROFILE)
        if not os.path.isfile(path):
            raise HTTPException(status_code=404, detail={"message": "Photo introuvable."})
        return FileResponse(
            path, media_type=_sniff_image(path),
            headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise server_error(e)
