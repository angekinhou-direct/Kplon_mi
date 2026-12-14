#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Routes ajoutées pour le frontend (toutes protégées, montées sous /api/core) :

  Profil        /user/me  /user/update  /user/change_password
  Annuaire      /user/search  /user/by_ids
  Groupes       /group/mine  /group/detail
  Questionnaires /question/available  /question/managed
  Dashboard     /dashboard/me   (selon le rôle : admin, mentor, bachelier)
"""

import os
import re
import json
from datetime import timedelta
from fastapi import APIRouter, Request, Depends
from kplonmi.utils.limiter import limiter
from kplonmi.configs.config import (
    LIMITE, PROFILE_DIR, DEFAULT_PROFILE, NBF, TOKEN_LIFETIME, INACTIVITY_DAYS,
    MIN_GROUP_SIZE, MAX_GROUP, MIN_RESPONSES_FOR_RESULTS,
)
from kplonmi.utils.server_error import _server_error as server_error
from kplonmi.utils.http_errors import db_error_to_http
from kplonmi.utils.crypto_utils import acheckpw, ahashpw
from kplonmi.utils.jwt_utils import create_token
from kplonmi.utils.datetime_utils import utcnow
from kplonmi.utils.models_utils import (
    dump_user, dump_group, dump_public_user, dump_question,
)
from kplonmi.utils.qr_utils import parse_questionnaire, aggregate
from kplonmi.api._state import ADMIN_JWT_KEYS
from kplonmi.api.state import get_db_manager
from kplonmi.api.current_user import get_current_user
from kplonmi.api.auth_router import password_problem
from kplonmi.api.models.extra_model import (
    UpdateProfileData, ChangePasswordData, SearchUsersData, UsersByIdsData, GroupDetailData,
)
from kplonmi.managers.models import KplonmiUser, AcountType
from kplonmi.managers.db_errors import DBError, AdminOnlyError

router = APIRouter()

_PHONE_RE = re.compile(r"^[0-9+()\-. ]{6,30}$")


def _is_admin(me) -> bool:
    return me.acount_type == AcountType.ADMIN


def _fail(message: str, **extra) -> dict:
    return {"success": False, "data": None, "message": message, **extra}


# =============================================================================
# Profil
# =============================================================================

@router.post("/user/me")
@limiter.limit(f"{LIMITE}/minute")
async def user_me(request: Request, me: KplonmiUser = Depends(get_current_user)):
    """Mon profil complet (identité comprise)."""
    try:
        return {"success": True, "data": dump_user(me), "message": "OK."}
    except Exception as e:
        raise server_error(e)


@router.post("/user/update")
@limiter.limit(f"{LIMITE}/minute")
async def update_profile(
    request: Request, data: UpdateProfileData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Modifie MON profil (champs envoyés seulement). Si le username change, un nouveau token est
    renvoyé (le token contient le username) : le client doit le remplacer."""
    try:
        db_m = await get_db_manager()
        changes = data.model_dump(exclude_unset=True, exclude_none=True)
        for k in ("username", "nom", "prenom", "email", "telephone", "filiere"):
            if k in changes:
                changes[k] = " ".join(str(changes[k]).split()) if k != "email" else str(changes[k]).strip()
                if not changes[k]:
                    return _fail(f"Le champ « {k} » ne peut pas être vide.")
        if not changes:
            return _fail("Rien à modifier.")

        if "email" in changes and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", changes["email"]):
            return _fail("Adresse email invalide.")
        if "telephone" in changes and not _PHONE_RE.match(changes["telephone"]):
            return _fail("Numéro de téléphone invalide.")

        # Unicité (hors soi-même)
        if "username" in changes and changes["username"] != me.username \
                and await db_m.username_exists(changes["username"]):
            return _fail("Ce nom d'utilisateur est déjà pris.", code="DuplicateObject", field="username")
        if "email" in changes and changes["email"] != me.email \
                and await db_m.email_exists(changes["email"]):
            return _fail("Cet email est déjà utilisé.", code="DuplicateObject", field="email")
        if "telephone" in changes and changes["telephone"] != me.telephone \
                and await db_m.telephone_exists(changes["telephone"]):
            return _fail("Ce numéro est déjà utilisé.", code="DuplicateObject", field="telephone")

        old_photo = None
        if "profile_path" in changes:
            base = os.path.basename(changes["profile_path"])
            if base != DEFAULT_PROFILE and base not in os.listdir(PROFILE_DIR):
                return _fail("Photo introuvable : envoyez-la d'abord.")
            changes["profile_path"] = base
            if base != me.profile_path and me.profile_path and me.profile_path != DEFAULT_PROFILE:
                old_photo = me.profile_path

        old_username = me.username
        ok = await db_m.update_user(me, **changes)
        if not ok:
            return _fail("Mise à jour impossible.")

        if old_photo:      # on libère l'ancienne photo (au mieux)
            try:
                path = os.path.join(PROFILE_DIR, os.path.basename(old_photo))
                if os.path.isfile(path):
                    os.remove(path)
            except Exception as e:
                print(f"   ⚠️  ancienne photo non supprimée: {type(e).__name__}: {e}")

        fresh = (await db_m.list_user(id=me.id, limit=1))[0]
        token = None
        if fresh.username != old_username:
            token = create_token(
                data={"username": fresh.username},
                key=ADMIN_JWT_KEYS, exp=TOKEN_LIFETIME, not_before=NBF,
            )
        return {"success": True, "data": dump_user(fresh), "token": token, "message": "Profil mis à jour."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/user/change_password")
@limiter.limit("10/minute")
async def change_password(
    request: Request, data: ChangePasswordData,
    me: KplonmiUser = Depends(get_current_user),
):
    try:
        if not me.password_hash or not await acheckpw(data.old_password, me.password_hash):
            return _fail("Ancien mot de passe incorrect.")
        problem = password_problem(data.new_password)
        if problem:
            return _fail(problem)
        db_m = await get_db_manager()
        if not await db_m.update_user(me, password_hash=(await ahashpw(data.new_password)).decode()):
            return _fail("Mise à jour impossible.")
        return {"success": True, "data": None, "message": "Mot de passe modifié."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Annuaire (profils publics : username, photo, filière, rôle)
# =============================================================================

@router.post("/user/search")
@limiter.limit(f"{LIMITE}/minute")
async def search_users(
    request: Request, data: SearchUsersData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Recherche partielle par username (pour démarrer une conversation)."""
    try:
        db_m = await get_db_manager()
        users = await db_m.search_users(data.q, acount_type=data.acount_type, limit=data.limit)
        return {"success": True, "data": [dump_public_user(u) for u in users], "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/user/by_ids")
@limiter.limit(f"{LIMITE}/minute")
async def users_by_ids(
    request: Request, data: UsersByIdsData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Profils publics d'une liste d'ids (noms et photos des expéditeurs d'une conversation).
    Les comptes supprimés n'apparaissent pas : le client affiche « Utilisateur supprimé »."""
    try:
        db_m = await get_db_manager()
        users = await db_m.list_users_by_ids(data.ids)
        return {"success": True, "data": [dump_public_user(u) for u in users], "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Groupes
# =============================================================================

@router.post("/group/mine")
@limiter.limit(f"{LIMITE}/minute")
async def my_groups(request: Request, me: KplonmiUser = Depends(get_current_user)):
    """Les groupes où j'ai accès : mentorat (membre ou mentor) + communautés de mon rôle.
    Admin : tous. (Avant, `/group/list` ne rendait pas les communautés auxquelles on a accès par rôle.)"""
    try:
        db_m = await get_db_manager()
        if _is_admin(me):
            groups = await db_m.list_groups(limit=None)
        else:
            groups = await db_m.list_groups(limit=None, user_ids=[me.id], is_community=False)
            for g in await db_m.list_groups(limit=None, is_community=True):
                if db_m.can_access_group(g, me):
                    groups.append(g)
        groups.sort(key=lambda g: g.updated_at or g.created_at, reverse=True)
        return {"success": True, "data": [dump_group(g) for g in groups], "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/group/detail")
@limiter.limit(f"{LIMITE}/minute")
async def group_detail(
    request: Request, data: GroupDetailData,
    me: KplonmiUser = Depends(get_current_user),
):
    """Un groupe avec son mentor et ses membres (profils publics). Accès : membres et admin ;
    communauté : selon le rôle. Une communauté n'a pas de liste de membres (audience ouverte)."""
    try:
        db_m = await get_db_manager()
        group = await db_m.get_group_for_user(data.group_id, me.id)
        ids = []
        if not group.is_community:
            try:
                ids = [i for i in json.loads(group.mentores_id or "[]") if isinstance(i, int)]
            except Exception:
                ids = []
        if group.mentor_id is not None:
            ids.append(group.mentor_id)
        users = {u.id: u for u in await db_m.list_users_by_ids(ids)}
        return {
            "success": True,
            "data": {
                "group": dump_group(group),
                "mentor": dump_public_user(users[group.mentor_id]) if group.mentor_id in users else None,
                "members": [
                    dump_public_user(users[i]) for i in ids
                    if i in users and i != group.mentor_id
                ],
                "members_listed": not group.is_community,
            },
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Questionnaires
# =============================================================================

async def _my_group_ids(db_m, me) -> set[int]:
    groups = await db_m.list_groups(limit=None, user_ids=[me.id], is_community=False)
    return {g.id for g in groups}


@router.post("/question/available")
@limiter.limit(f"{LIMITE}/minute")
async def questions_available(request: Request, me: KplonmiUser = Depends(get_current_user)):
    """Les questionnaires ouverts qui me concernent, avec `has_responded` et `can_answer`.
    Public (sans groupe) : tout le monde. Ciblé sur un groupe : les bacheliers de ce groupe."""
    try:
        db_m = await get_db_manager()
        mine = await _my_group_ids(db_m, me)
        qs = await db_m.list_questions(limit=None, is_open=True)
        items = []
        group_names: dict[int, str] = {}
        owner_ids = set()
        for q in qs:
            targeted = q.group_id is not None
            can_answer = (
                (not targeted)
                or (me.acount_type == AcountType.MENTORE and q.group_id in mine)
            )
            visible = can_answer or _is_admin(me) or (targeted and q.group_id in mine) or q.owner_id == me.id
            if not visible:
                continue
            d = dump_question(q, with_content=False)
            d["can_answer"] = can_answer
            d["has_responded"] = await db_m.has_responded(q.id, me.id)
            if targeted:
                if q.group_id not in group_names:
                    gs = await db_m.list_groups(ids=[q.group_id], limit=1)
                    group_names[q.group_id] = gs[0].name if gs else ""
                d["group_name"] = group_names[q.group_id]
            owner_ids.add(q.owner_id)
            items.append(d)
        owners = {u.id: dump_public_user(u) for u in await db_m.list_users_by_ids(list(owner_ids))}
        for d in items:
            d["owner"] = owners.get(d["owner_id"])
        return {"success": True, "data": items, "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


@router.post("/question/managed")
@limiter.limit(f"{LIMITE}/minute")
async def questions_managed(request: Request, me: KplonmiUser = Depends(get_current_user)):
    """Les questionnaires que je gère (les miens ; admin : tous), avec le nombre de réponses reçues."""
    try:
        db_m = await get_db_manager()
        if _is_admin(me):
            qs = await db_m.list_questions(limit=None)
        else:
            qs = await db_m.list_questions(limit=None, owner_ids=[me.id])
        items, group_names = [], {}
        for q in qs:
            d = dump_question(q, with_content=False)
            d["n_responses"] = await db_m.count_responses(q.id)
            d["min_for_results"] = MIN_RESPONSES_FOR_RESULTS
            if q.group_id is not None:
                if q.group_id not in group_names:
                    gs = await db_m.list_groups(ids=[q.group_id], limit=1)
                    group_names[q.group_id] = gs[0].name if gs else ""
                d["group_name"] = group_names[q.group_id]
            items.append(d)
        owners = {u.id: dump_public_user(u) for u in await db_m.list_users_by_ids([d["owner_id"] for d in items])}
        for d in items:
            d["owner"] = owners.get(d["owner_id"])
        return {"success": True, "data": items, "message": "OK."}
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)


# =============================================================================
# Dashboard (selon le rôle)
# =============================================================================

def _iso(dt) -> str | None:
    return dt.isoformat() if dt else None


async def _satisfaction(db_m, group_id: int, owner_id: int) -> dict | None:
    """Note moyenne (sur 5) du questionnaire le plus récent ayant assez de réponses, parmi ceux de
    `owner_id` seulement : les résultats ne se voient que chez l'auteur du questionnaire (et l'admin)."""
    for q in await db_m.list_questions(limit=20, group_ids=[group_id], owner_ids=[owner_id]):
        n = await db_m.count_responses(q.id)
        if n < MIN_RESPONSES_FOR_RESULTS:
            continue
        try:
            agg = aggregate(parse_questionnaire(q.content), await db_m.list_response_contents(q.id))
        except Exception:
            continue
        avgs = [i["average"] for i in agg["items"] if i.get("kind") == "rating" and i.get("average") is not None]
        if not avgs:
            continue
        return {
            "question_id": q.id, "title": q.title, "period": q.period,
            "average": round(sum(avgs) / len(avgs), 2), "n_responses": n,
        }
    return None


async def _group_report(db_m, group, since, owner_id: int) -> dict:
    """Activité d'un groupe de mentorat : par membre, avec signalement des inactifs."""
    activity = await db_m.group_activity(group.id, since)
    ids = db_m.group_member_ids(group)
    users = {u.id: u for u in await db_m.list_users_by_ids(ids)}
    rows = []
    for uid in ids:
        u = users.get(uid)
        if u is None:
            continue
        a = activity.get(uid, {"messages_total": 0, "messages_recent": 0, "last_at": None})
        rows.append({
            "user": dump_public_user(u),
            "is_mentor": uid == group.mentor_id,
            "messages_total": a["messages_total"],
            "messages_recent": a["messages_recent"],
            "last_at": _iso(a["last_at"]),
            "inactive": a["messages_recent"] == 0,
        })
    rows.sort(key=lambda r: (not r["is_mentor"], r["messages_recent"]))
    qs = await db_m.list_questions(limit=None, group_ids=[group.id])
    return {
        "group": dump_group(group),
        "members": rows,
        "messages_recent": sum(r["messages_recent"] for r in rows),
        "messages_total": sum(r["messages_total"] for r in rows),
        "inactive_count": sum(1 for r in rows if r["inactive"] and not r["is_mentor"]),
        "questions": {
            "total": len(qs), "open": sum(1 for q in qs if q.is_open),
        },
        "satisfaction": await _satisfaction(db_m, group.id, owner_id),
    }


@router.post("/dashboard/me")
@limiter.limit(f"{LIMITE}/minute")
async def dashboard(request: Request, me: KplonmiUser = Depends(get_current_user)):
    try:
        db_m = await get_db_manager()
        since = utcnow() - timedelta(days=INACTIVITY_DAYS)
        base = {
            "since_days": INACTIVITY_DAYS, "min_group_size": MIN_GROUP_SIZE, "max_group": MAX_GROUP,
            "min_responses": MIN_RESPONSES_FOR_RESULTS,
        }

        if _is_admin(me):
            stats = await db_m.global_stats(since)
            stats["inactive"] = {
                role: [dump_public_user(u) for u in users] for role, users in stats["inactive"].items()
            }
            # Alertes (cahier P2) : groupes à surveiller
            groups = await db_m.list_groups(limit=None, is_community=False)
            alerts = []
            for g in groups:
                if g.mentor_id is None:
                    alerts.append({"kind": "no_mentor", "group_id": g.id, "group_name": g.name})
                if g.n_member < MIN_GROUP_SIZE:
                    alerts.append({
                        "kind": "small_group", "group_id": g.id, "group_name": g.name, "n_member": g.n_member,
                    })
            return {"success": True, "data": {**base, "role": "admin", "stats": stats, "alerts": alerts},
                    "message": "OK."}

        if me.acount_type == AcountType.MENTOR:
            groups = await db_m.list_groups(limit=None, mentor_id=me.id, is_community=False)
            reports = [await _group_report(db_m, g, since, me.id) for g in groups]
            return {"success": True, "data": {**base, "role": "mentor", "groups": reports}, "message": "OK."}

        # bachelier
        groups = await db_m.list_groups(limit=None, user_ids=[me.id], is_community=False)
        mine_rows = []
        for g in groups:
            act = await db_m.group_activity(g.id, since)
            a = act.get(me.id, {"messages_total": 0, "messages_recent": 0, "last_at": None})
            mine_rows.append({
                "group": dump_group(g),
                "my_messages_total": a["messages_total"],
                "my_messages_recent": a["messages_recent"],
                "my_last_at": _iso(a["last_at"]),
                "group_messages_recent": sum(v["messages_recent"] for v in act.values()),
            })
        group_ids = {g.id for g in groups}
        pending = 0
        for q in await db_m.list_questions(limit=None, is_open=True):
            if q.group_id is None or q.group_id in group_ids:
                if not await db_m.has_responded(q.id, me.id):
                    pending += 1
        convs = await db_m.list_user_conversations(me.id, limit=None)
        return {
            "success": True,
            "data": {**base, "role": "mentore", "groups": mine_rows,
                     "pending_questions": pending, "conversations": len(convs)},
            "message": "OK.",
        }
    except DBError as e:
        raise db_error_to_http(e)
    except Exception as e:
        raise server_error(e)
