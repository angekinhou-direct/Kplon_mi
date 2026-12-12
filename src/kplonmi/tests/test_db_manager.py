#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 07:11:54 2026

@author: hounsousamuel
"""

import os
import json
from kplonmi.managers.db_manager import (
    DBManager, AdminAlreadyExists, DuplicateObject, InvalidReferenceError,
    GroupFullError, MentorGroupLimitError,
)
from kplonmi.managers.models import (
    KplonmiUser, Conversation, Message, Group,
    UsagePlan, AcountType, MessageSource, HubDocSource,
)
from kplonmi.utils.models_utils import dump_user

# ======================================================================
#                               TESTS
# ======================================================================

async def test_db_manager():
    """Test complet du DBManager."""

    print("=" * 60)
    print("🧪 TEST DB MANAGER")
    print("=" * 60)

    import tempfile
    import asyncio
    import traceback

    # ------------------------------------------------------------------
    # 1. Base de données temporaire
    # ------------------------------------------------------------------
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    db_url = f"sqlite+aiosqlite:///{db_path}"
    print(f"\n📁 Base de données: {db_path}")

    # ------------------------------------------------------------------
    # 2. Initialisation
    # ------------------------------------------------------------------
    manager = DBManager(db_url)
    await manager.init_db()
    print("✅ Base initialisée")

    # ------------------------------------------------------------------
    # 3. admin_exists sur base vide
    # ------------------------------------------------------------------
    print("\n🔍 Test 1: admin_exists (base vide)...")
    exists = await manager.admin_exists()
    print(f"   admin_exists() = {exists}")
    print(f"   {'✅' if exists is False else '⚠️ '} Attendu: False, obtenu: {exists}")

    # ------------------------------------------------------------------
    # 4. Création Admin
    # ------------------------------------------------------------------
    print("\n🔍 Test 2: création Admin...")
    admin = None
    try:
        admin = await manager.create_user(
            "admin",
            nom="Hounsou",
            prenom="Samuel",
            username="samuel",
            email="samuel@test.com",
            telephone="+22900000000",
            filiere="Génie Logiciel",
        )
        if isinstance(admin, KplonmiUser) and admin.acount_type == AcountType.ADMIN:
            print(f"   ✅ Admin créé: id={admin.id}, username={admin.username}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(admin).__name__} → {admin!r}")
            if asyncio.iscoroutine(admin):
                print("   Tentative d'await manuel du coroutine retourné...")
                try:
                    real = await admin
                    print(f"      → Résultat: {type(real).__name__} → {real!r}")
                except Exception as e:
                    print(f"      ❌ {type(e).__name__}: {e}")
    except AdminAlreadyExists as e:
        print(f"   ❌ AdminAlreadyExists levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")
        traceback.print_exc()

    # ------------------------------------------------------------------
    # 5. admin_exists après création
    # ------------------------------------------------------------------
    print("\n🔍 Test 3: admin_exists après création...")
    exists = await manager.admin_exists()
    print(f"   admin_exists() = {exists}")
    print(f"   {'✅' if exists is True else '⚠️ '} Attendu: True, obtenu: {exists}")

    # ------------------------------------------------------------------
    # 6. Deuxième Admin (doit échouer)
    # ------------------------------------------------------------------
    print("\n🔍 Test 4: deuxième Admin (doit lever AdminAlreadyExists)...")
    try:
        admin2 = await manager.create_user(
            "admin",
            nom="Autre",
            prenom="Admin",
            username="autre_admin",
            email="autre@test.com",
            telephone="+22900000001",
            filiere="Génie Logiciel",
        )
        print(f"   ⚠️  Aucune erreur levée. Retour: {type(admin2).__name__} → {admin2!r}")
        if asyncio.iscoroutine(admin2):
            try:
                real = await admin2
                print(f"      → Résultat: {type(real).__name__} → {real!r}")
            except Exception as e:
                print(f"      ❌ {type(e).__name__}: {e}")
    except AdminAlreadyExists as e:
        print(f"   ✅ AdminAlreadyExists levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 7. Création Mentor
    # ------------------------------------------------------------------
    print("\n🔍 Test 5: création Mentor...")
    mentor = None
    try:
        mentor = await manager.create_user(
            "mentor",
            nom="Koffi",
            prenom="Mentor",
            username="mentor1",
            email="mentor1@test.com",
            telephone="+22900000002",
            filiere="Mathématiques",
            plan=UsagePlan.STANDARD,
        )
        if isinstance(mentor, KplonmiUser) and mentor.acount_type == AcountType.MENTOR:
            print(f"   ✅ Mentor créé: id={mentor.id}, username={mentor.username}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(mentor).__name__} → {mentor!r}")
            if asyncio.iscoroutine(mentor):
                print("   Tentative d'await manuel du coroutine retourné...")
                try:
                    real = await mentor
                    print(f"      → Résultat: {type(real).__name__} → {real!r}")
                except Exception as e:
                    print(f"      ❌ {type(e).__name__}: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 8. Création Mentore
    # ------------------------------------------------------------------
    print("\n🔍 Test 6: création Mentore...")
    mentore = None
    try:
        mentore = await manager.create_user(
            "mentore",
            nom="Dossou",
            prenom="Apprenant",
            username="mentore1",
            email="mentore1@test.com",
            telephone="+22900000003",
            filiere="Réseaux",
            plan=UsagePlan.FREE,
        )
        if isinstance(mentore, KplonmiUser) and mentore.acount_type == AcountType.MENTORE:
            print(f"   ✅ Mentore créé: id={mentore.id}, username={mentore.username}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(mentore).__name__} → {mentore!r}")
            if asyncio.iscoroutine(mentore):
                print("   Tentative d'await manuel du coroutine retourné...")
                try:
                    real = await mentore
                    print(f"      → Résultat: {type(real).__name__} → {real!r}")
                except Exception as e:
                    print(f"      ❌ {type(e).__name__}: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 9. user_type invalide
    # ------------------------------------------------------------------
    print("\n🔍 Test 7: création avec user_type invalide...")
    try:
        result = await manager.create_user(
            "inconnu",
            nom="X", prenom="Y", username="z",
            email="z@test.com", telephone="+000", filiere="F",
        )
        print(f"   Résultat: {result!r}")
        print(f"   {'✅' if result is None else '⚠️ '} Attendu: None, obtenu: {result!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 10. list_user : tous
    # ------------------------------------------------------------------
    print("\n🔍 Test 8: list_user() (tous)...")
    try:
        users = await manager.list_user()
        print(f"   {len(users)} utilisateur(s) trouvé(s)")
        for u in users:
            print(f"      - {u.username} ({type(u).__name__}, plan={u.plan})")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 11. list_user par acount_type
    # ------------------------------------------------------------------
    for label, at in [
        ("ADMIN",   AcountType.ADMIN),
        ("MENTOR",  AcountType.MENTOR),
        ("MENTORE", AcountType.MENTORE),
    ]:
        print(f"\n🔍 Test 9.{label}: list_user(acount_type={label})...")
        try:
            res = await manager.list_user(acount_type=at)
            print(f"   {len(res)} résultat(s)")
            for u in res:
                print(f"      - {u.username}")
        except Exception as e:
            print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 12. list_user par username
    # ------------------------------------------------------------------
    print("\n🔍 Test 10: list_user(username='mentor1')...")
    try:
        res = await manager.list_user(username="mentor1")
        print(f"   {len(res)} résultat(s)")
        for u in res:
            print(f"      - {u.username}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 13. list_user par email
    # ------------------------------------------------------------------
    print("\n🔍 Test 11: list_user(email='mentore1@test.com')...")
    try:
        res = await manager.list_user(email="mentore1@test.com")
        print(f"   {len(res)} résultat(s)")
        for u in res:
            print(f"      - {u.username} ({u.email})")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 14. list_user par filiere
    # ------------------------------------------------------------------
    print("\n🔍 Test 12: list_user(filiere='Mathématiques')...")
    try:
        res = await manager.list_user(filiere="Mathématiques")
        print(f"   {len(res)} résultat(s)")
        for u in res:
            print(f"      - {u.username} (filière: {u.filiere})")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 15. list_user par plan
    # ------------------------------------------------------------------
    print("\n🔍 Test 13: list_user(plan=UsagePlan.STANDARD)...")
    try:
        res = await manager.list_user(plan=UsagePlan.STANDARD)
        print(f"   {len(res)} résultat(s)")
        for u in res:
            print(f"      - {u.username} (plan: {u.plan})")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 16. list_user avec limit
    # ------------------------------------------------------------------
    print("\n🔍 Test 14: list_user(limit=1)...")
    try:
        res = await manager.list_user(limit=1)
        print(f"   {'✅' if len(res) == 1 else '⚠️ '} Attendu: 1, obtenu: {len(res)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 17. list_user avec acount_type invalide (str au lieu de StrEnum)
    # ------------------------------------------------------------------
    print("\n🔍 Test 15: list_user(acount_type='admin') → doit lever TypeError...")
    try:
        res = await manager.list_user(acount_type="admin")
        print(f"   ⚠️  Aucune erreur levée, {len(res)} résultat(s)")
    except TypeError as e:
        print(f"   ✅ TypeError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 18. list_user avec plan invalide
    # ------------------------------------------------------------------
    print("\n🔍 Test 16: list_user(plan='standard') → doit lever TypeError...")
    try:
        res = await manager.list_user(plan="standard")
        print(f"   ⚠️  Aucune erreur levée, {len(res)} résultat(s)")
    except TypeError as e:
        print(f"   ✅ TypeError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 19. create_conversation (créée AVANT le message : FK maintenant actives)
    # ------------------------------------------------------------------
    print("\n🔍 Test 17: create_conversation...")
    conv = None
    try:
        conv = await manager.create_conversation(sender_id=admin.id, receiver_id=mentor.id)
        if isinstance(conv, Conversation):
            print(f"   ✅ Conversation créée: id={conv.id}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(conv).__name__} → {conv!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 18: create_message...")
    msg = None
    try:
        msg = await manager.create_message(
            content="Hello world",
            source=MessageSource.USER,
            conversation_id=conv.id if conv else None,
        )
        if isinstance(msg, Message):
            print(f"   ✅ Message créé: id={msg.id}, content={msg.content}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(msg).__name__} → {msg!r}")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 19: create_group...")
    try:
        # Group n'a pas de champ "user_id" — les membres sont dans mentores_id (JSON).
        # Ici : groupe minimal, _check_group_consistency calcule is_full=False.
        group = await manager.create_group(name="Test Group")
        if isinstance(group, Group):
            print(f"   ✅ Groupe créé: id={group.id}, is_full={group.is_full}")
        else:
            print(f"   ⚠️  Retour inattendu: type={type(group).__name__} → {group!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 22. merger_object avec un nouvel objet (insertion)
    # ------------------------------------------------------------------
    print("\n🔍 Test 20: merger_object (nouvel objet)...")
    try:
        manual_mentor = KplonmiUser(
            acount_type=AcountType.MENTOR,
            nom="Manual",
            prenom="Mentor",
            username="manual_mentor",
            email="manual@test.com",
            telephone="+22900000099",
            filiere="Test",
        )
        merged, success = await manager.merger_object(manual_mentor)
        print(f"   success={success}, merged={type(merged).__name__ if merged else None} → {merged!r}")
        if success and isinstance(merged, KplonmiUser):
            print(f"   ✅ Objet mergé (id={merged.id})")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 23. merger_object avec objet invalide (None)
    # ------------------------------------------------------------------
    print("\n🔍 Test 21: merger_object(None) → doit retourner (None, False)...")
    try:
        merged, success = await manager.merger_object(None)
        print(f"   merged={merged!r}, success={success}")
        print(f"   {'✅' if (merged is None and success is False) else '⚠️ '} Attendu: (None, False)")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 24. validate_model_kwargs — cas valides / invalides
    #     (acount_type est maintenant un champ obligatoire de KplonmiUser)
    # ------------------------------------------------------------------
    ok_kwargs = {
        "acount_type": AcountType.MENTOR,
        "nom": "Test", "prenom": "U", "username": "u",
        "email": "u@u.com", "telephone": "+0", "filiere": "F",
    }

    def verdict(cond, ok_msg, ko_msg):
        print(f"   {'✅' if cond else '❌'} {ok_msg if cond else ko_msg}")

    print("\n🔍 Test 22: validate_model_kwargs (kwargs valides)...")
    try:
        result = DBManager.validate_model_kwargs(KplonmiUser, dict(ok_kwargs))
        print(f"   ✅ Validation OK, clés: {sorted(result.keys())}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 23: validate_model_kwargs (champ obligatoire manquant)...")
    try:
        DBManager.validate_model_kwargs(KplonmiUser, {"nom": "Test"})
        print("   ⚠️  Aucune erreur levée (attendu: ValueError)")
    except ValueError as e:
        print(f"   ✅ ValueError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    print("\n🔍 Test 24: validate_model_kwargs (champ inconnu)...")
    try:
        DBManager.validate_model_kwargs(KplonmiUser, {**ok_kwargs, "champ_inexistant": "X"})
        print("   ⚠️  Aucune erreur levée (attendu: ValueError)")
    except ValueError as e:
        print(f"   ✅ ValueError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    print("\n🔍 Test 25: validate_model_kwargs (mauvais type)...")
    try:
        DBManager.validate_model_kwargs(KplonmiUser, {**ok_kwargs, "nom": 123})
        print("   ⚠️  Aucune erreur levée (attendu: ValueError)")
    except ValueError as e:
        print(f"   ✅ ValueError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    print("\n🔍 Test 26: validate_model_kwargs avec 'plan' (Optional[UsagePlan])...")
    try:
        DBManager.validate_model_kwargs(
            KplonmiUser, {**ok_kwargs, "plan": UsagePlan.STANDARD}
        )
        print("   ✅ Validation OK avec plan")
    except TypeError as e:
        print(f"   ⚠️  TypeError: {e}")
    except ValueError as e:
        print(f"   ⚠️  ValueError: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 27: validate_model_kwargs(partial=True) (modification partielle)...")
    try:
        res = DBManager.validate_model_kwargs(KplonmiUser, {"nom": "Seul"}, partial=True)
        verdict(res == {"nom": "Seul"}, "Un seul champ accepté", f"obtenu {res!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 28. Unicité GLOBALE : un username / email / telephone ne peut exister
    #     qu'une fois, quel que soit le rôle (c'était le but de la table unique)
    # ------------------------------------------------------------------
    print("\n🔍 Test 28: unicité globale (doublon avec le mentor1, créé en mentoré)...")
    dup_base = dict(nom="Dup", prenom="Dup", filiere="F")
    dup_cases = [
        ("username", dict(username="mentor1", email="d1@test.com", telephone="+22900000201")),
        ("email", dict(username="dup2", email="mentor1@test.com", telephone="+22900000202")),
        ("telephone", dict(username="dup3", email="d3@test.com", telephone="+22900000002")),
    ]
    for label, extra in dup_cases:
        try:
            r = await manager.create_user("mentore", **dup_base, **extra)
            print(f"   ❌ {label} en double accepté: {r!r}")
        except DuplicateObject:
            print(f"   ✅ DuplicateObject levée pour {label}")
        except Exception as e:
            print(f"   ❌ Exception inattendue ({label}): {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 29. Mentoré rattaché à un mentor + relations dans les deux sens
    # ------------------------------------------------------------------
    print("\n🔍 Test 29: mentoré avec mentor_id + relations mentor.mentores / mentore.mentor...")
    mentore2 = None
    try:
        mentore2 = await manager.create_user(
            "mentore",
            nom="Eleve", prenom="Deux", username="mentore2",
            email="mentore2@test.com", telephone="+22900000004",
            filiere="Mathématiques", mentor_id=mentor.id,
        )
        verdict(mentore2 is not None and mentore2.mentor_id == mentor.id,
                f"Mentoré créé (id={mentore2.id}) rattaché au mentor {mentor.id}",
                f"Retour inattendu: {mentore2!r}")
        m_fresh = (await manager.list_user(acount_type=AcountType.MENTOR, username="mentor1"))[0]
        e_fresh = (await manager.list_user(acount_type=AcountType.MENTORE, username="mentore2"))[0]
        names = [x.username for x in m_fresh.mentores]
        verdict("mentore2" in names, f"mentor.mentores = {names}", f"mentore2 absent de {names}")
        verdict(e_fresh.mentor is not None and e_fresh.mentor.username == "mentor1",
                "mentore.mentor = mentor1", f"mentore.mentor = {e_fresh.mentor!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 30. Règles sur mentor_id
    # ------------------------------------------------------------------
    print("\n🔍 Test 30: liens mentor invalides (doivent lever ValueError)...")
    bad_links = [
        ("mentor_id inexistant", "mentore", 9999),
        ("mentor_id qui pointe vers un mentoré", "mentore", mentore.id if mentore else 1),
        ("un mentor avec un mentor_id", "mentor", mentor.id),
    ]
    for i, (label, utype, mid) in enumerate(bad_links):
        try:
            r = await manager.create_user(
                utype, nom="B", prenom="B", username=f"bad{i}",
                email=f"bad{i}@test.com", telephone=f"+2290000040{i}",
                filiere="F", mentor_id=mid,
            )
            print(f"   ❌ {label} accepté: {r!r}")
        except ValueError as e:
            print(f"   ✅ ValueError pour « {label} »")
        except Exception as e:
            print(f"   ❌ Exception inattendue ({label}): {type(e).__name__}: {e}")

    print("\n🔍 Test 31: list_user(mentor_id=...)...")
    try:
        res = await manager.list_user(mentor_id=mentor.id)
        verdict([u.username for u in res] == ["mentore2"],
                "Seul mentore2 est rattaché au mentor1",
                f"obtenu {[u.username for u in res]}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 32-33. update_user (modification partielle)
    # ------------------------------------------------------------------
    print("\n🔍 Test 32: update_user (partiel) + updated_at rafraîchi...")
    try:
        before = mentore2.updated_at
        okay = await manager.update_user(mentore2, filiere="Réseaux", password_hash="hash-secret")
        again = (await manager.list_user(username="mentore2"))[0]
        verdict(okay and mentore2.filiere == "Réseaux" and again.filiere == "Réseaux",
                "filiere modifiée sur l'objet ET en base", f"ok={okay}, base={again.filiere}")
        verdict(again.updated_at > before, "updated_at a avancé",
                f"updated_at inchangé ({before} -> {again.updated_at})")
        verdict(again.nom == "Eleve", "les autres champs sont intacts", f"nom={again.nom}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 33: update_user refusés (rôle, doublon, mauvais mentor)...")
    for label, kw, exc in [
        ("changer le rôle", dict(acount_type=AcountType.ADMIN), ValueError),
        ("modifier l'id", dict(id=999), ValueError),
        ("username déjà pris", dict(username="mentor1"), DuplicateObject),
        ("mentor_id vers un mentoré", dict(mentor_id=mentore.id if mentore else 1), ValueError),
    ]:
        try:
            await manager.update_user(mentore2, **kw)
            print(f"   ❌ « {label} » accepté")
        except exc:
            print(f"   ✅ {exc.__name__} pour « {label} »")
        except Exception as e:
            print(f"   ❌ Exception inattendue ({label}): {type(e).__name__}: {e}")
    verdict(mentore2.username == "mentore2" and mentore2.acount_type == AcountType.MENTORE,
            "l'objet de l'appelant est resté intact après les échecs",
            f"username={mentore2.username}, rôle={mentore2.acount_type}")

    print("\n🔍 Test 34: update_message partiel (un seul champ)...")
    try:
        okay = await manager.update_message(msg, content="Message modifié")
        verdict(okay and msg.content == "Message modifié" and msg.source == MessageSource.USER,
                "content modifié, source intacte", f"ok={okay}, content={msg.content!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 35. dump_user
    # ------------------------------------------------------------------
    print("\n🔍 Test 35: dump_user (champs sensibles, mentores / mentor)...")
    try:
        m_fresh = (await manager.list_user(acount_type=AcountType.MENTOR, username="mentor1"))[0]
        e_fresh = (await manager.list_user(acount_type=AcountType.MENTORE, username="mentore2"))[0]
        a_fresh = (await manager.list_user(acount_type=AcountType.ADMIN))[0]
        dm, de, da = dump_user(m_fresh), dump_user(e_fresh), dump_user(a_fresh)
        sensitive = {"password_hash", "secret_hash", "secret_hash2", "secret_question", "secret_question2"}
        verdict(not (sensitive & de.keys()), "mentoré : aucun champ sensible", f"fuite: {sensitive & de.keys()}")
        verdict(de.get("mentor", {}).get("username") == "mentor1" and not (sensitive & de["mentor"].keys()),
                "mentoré : « mentor » présent, sans champ sensible", f"mentor={de.get('mentor')!r}")
        verdict(any(x["username"] == "mentore2" for x in dm.get("mentores", []))
                and all(not (sensitive & x.keys()) for x in dm.get("mentores", [])),
                "mentor : « mentores » présent, sans champ sensible", f"mentores={dm.get('mentores')!r}")
        verdict("mentor" not in da and "mentores" not in da, "admin : dump seul", f"clés={sorted(da)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 36-38. Garde-fous
    # ------------------------------------------------------------------
    print("\n🔍 Test 36: list_user(username='') ne doit PAS renvoyer tout le monde...")
    try:
        async with manager.get_session() as sess:
            res = await manager.list_user(username="", session=sess)
        verdict(len(res) == 0, "Aucun résultat", f"{len(res)} résultat(s) (le filtre vide est ignoré !)")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 37: message vers une conversation inexistante (clé étrangère)...")
    try:
        bad = await manager.create_message(
            content="orphelin", source=MessageSource.USER, conversation_id=99990,
        )
        print(f"   ❌ accepté: {bad!r}")
    except InvalidReferenceError as e:
        print(f"   ✅ InvalidReferenceError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    print("\n🔍 Test 38: un 2e admin inséré directement est refusé par la base...")
    try:
        sneaky = KplonmiUser(
            acount_type=AcountType.ADMIN, nom="S", prenom="S", username="sneaky",
            email="sneaky@test.com", telephone="+22900000777", filiere="F",
        )
        merged, success = await manager.merger_object(sneaky)
        verdict(merged is None and success is False, "Refusé (None, False)", f"accepté: {merged!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ------------------------------------------------------------------
    # 39-40. HubDoc (nouvelles méthodes)
    # ------------------------------------------------------------------
    print("\n🔍 Test 39: create_hub_docs (source=public, nominal)...")
    try:
        doc = await manager.create_hub_docs(
            path="docs/rules.pdf",
            source=HubDocSource.PUBLIC,
            sender_id=admin.id,
        )
        verdict(doc is not None and doc.id is not None,
                f"HubDoc créé (id={doc.id if doc else None}, source={doc.source if doc else None})",
                f"Retour inattendu: {doc!r}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 40: create_hub_docs source=group sans group_id → doit lever ValueError...")
    try:
        bad = await manager.create_hub_docs(
            path="x.pdf", source=HubDocSource.GROUP, sender_id=admin.id,
        )
        print(f"   ❌ Accepté ({bad!r}) — la garde-fou a échoué")
    except ValueError as e:
        print(f"   ✅ ValueError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception inattendue: {type(e).__name__}: {e}")

    # ==================================================================
    # 41. add_to_group (nominal, doublons, inconnus, plein)
    # ==================================================================
    print("\n🔍 Test 41: add_to_group (nominal)...")
    mentore3 = None
    group2 = None
    try:
        mentore3 = await manager.create_user(
            "mentore", nom="Trois", prenom="M", username="mentore3",
            email="mentore3@test.com", telephone="+22900000005",
            filiere="F", mentor_id=mentor.id,
        )
        okay, added = await manager.add_to_group(group.id, [mentore.id, mentore3.id])
        verdict(okay and set(added) == {mentore.id, mentore3.id},
                f"Ajoutés: {added}", f"ok={okay}, added={added}")
        g = (await manager.list_groups(ids=[group.id]))[0]
        names = sorted(json.loads(g.mentores_id))
        verdict(g.n_member == 2 and names == sorted([mentore.id, mentore3.id]),
                f"n_member=2, mentores_id={names}",
                f"n_member={g.n_member}, mentores_id={names}")
        verdict(g.is_full is False, "is_full=False", f"is_full={g.is_full}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 42: add_to_group (doublons + inconnus ignorés)...")
    try:
        okay, added = await manager.add_to_group(
            group.id, [mentore.id, 9999, mentore.id]  # déjà présent + inexistant
        )
        verdict(okay is False and added == [],
                "Aucun ajout (déjà présent / inconnu)", f"ok={okay}, added={added}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 43: add_to_group sur groupe plein...")
    try:
        # On remplit le groupe 1 jusqu'à MAX_GROUP
        from kplonmi.configs.config import MAX_GROUP
        # Crée MAX_GROUP-2 mentores pour compléter
        to_add = []
        for i in range(MAX_GROUP - 2):
            u = await manager.create_user(
                "mentore", nom=f"F{i}", prenom="X",
                username=f"fill{i}", email=f"fill{i}@test.com",
                telephone=f"+2291000{i:04d}", filiere="F", mentor_id=mentor.id,
            )
            if u:
                to_add.append(u.id)
        okay, added = await manager.add_to_group(group.id, to_add)
        g = (await manager.list_groups(ids=[group.id]))[0]
        verdict(g.n_member == MAX_GROUP and g.is_full is True,
                f"Groupe plein (n_member={g.n_member}, is_full={g.is_full})",
                f"n_member={g.n_member}, is_full={g.is_full}")
        # Tente d'ajouter encore
        extra = await manager.create_user(
            "mentore", nom="X", prenom="Y", username="extra_fill",
            email="extra_fill@test.com", telephone="+22999999999",
            filiere="F", mentor_id=mentor.id,
        )
        try:
            okay2, added2 = await manager.add_to_group(group.id, [extra.id])
            print(f"   ❌ accepté sur groupe plein: ok={okay2}, added={added2}")
        except GroupFullError as e:
            print(f"   ✅ GroupFullError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 44. add_mentor_to_group
    # ==================================================================
    print("\n🔍 Test 44: add_mentor_to_group (nominal + idempotent + refus)...")
    try:
        group2 = await manager.create_group(name="Groupe 2")
        # nominal
        okay = await manager.add_mentor_to_group(group2.id, mentor.id, replace_mentor=False)
        verdict(okay, "Mentor rattaché", f"ok={okay}")
        g = (await manager.list_groups(ids=[group2.id]))[0]
        verdict(g.mentor_id == mentor.id, f"mentor_id={g.mentor_id}", f"mentor_id={g.mentor_id}")
        # idempotent
        okay = await manager.add_mentor_to_group(group2.id, mentor.id, replace_mentor=False)
        verdict(okay, "Idempotent (même mentor)", f"ok={okay}")
        # autre mentor, replace_mentor=False → refus
        other_mentor = await manager.create_user(
            "mentor", nom="Autre", prenom="M", username="mentor2",
            email="mentor2@test.com", telephone="+22900000006",
            filiere="F", plan=UsagePlan.STANDARD,
        )
        okay = await manager.add_mentor_to_group(group2.id, other_mentor.id, replace_mentor=False)
        verdict(okay is False, "Refus sans replace_mentor", f"ok={okay}")
        # autre mentor, replace_mentor=True → accepté
        okay = await manager.add_mentor_to_group(group2.id, other_mentor.id, replace_mentor=True)
        g = (await manager.list_groups(ids=[group2.id]))[0]
        verdict(okay and g.mentor_id == other_mentor.id,
                f"Remplacé par mentor {other_mentor.id}",
                f"ok={okay}, mentor_id={g.mentor_id}")
        # mentor_id inexistant
        okay = await manager.add_mentor_to_group(group2.id, 9999, replace_mentor=True)
        verdict(okay is False, "Refus mentor_id inconnu", f"ok={okay}")
        # groupe inexistant
        okay = await manager.add_mentor_to_group(9999, mentor.id, replace_mentor=True)
        verdict(okay is False, "Refus groupe inconnu", f"ok={okay}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 45. remove_from_group (nominal, delete_if_empty=True/False)
    # ==================================================================
    print("\n🔍 Test 45: remove_from_group nominal...")
    try:
        # group contient maintenant tous les fills + mentore + mentore3
        # On retire mentore3 seulement
        okay, removed = await manager.remove_from_group(group.id, [mentore3.id])
        g = (await manager.list_groups(ids=[group.id]))[0]
        members = json.loads(g.mentores_id)
        verdict(okay and removed == [mentore3.id] and mentore3.id not in members,
                f"mentore3 retiré ({removed})",
                f"ok={okay}, removed={removed}, members={members}")
        verdict(g.n_member == len(members) and g.is_full is False,
                f"n_member cohérent ({g.n_member})",
                f"n_member={g.n_member}, len(members)={len(members)}, is_full={g.is_full}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 46: remove_from_group (user absent)...")
    try:
        okay, removed = await manager.remove_from_group(group.id, [9999])
        verdict(okay is False and removed == [],
                "Refusé : user non membre", f"ok={okay}, removed={removed}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 47: remove_from_group (dernier membre, delete_if_empty=False)...")
    try:
        # On retire TOUS les membres du group2 (vide au départ)
        empty_group = await manager.create_group(name="Vide")
        u = await manager.create_user(
            "mentore", nom="Seul", prenom="M", username="solo",
            email="solo@test.com", telephone="+22999999998",
            filiere="F", mentor_id=mentor.id,
        )
        await manager.add_to_group(empty_group.id, [u.id])
        okay, removed = await manager.remove_from_group(
            empty_group.id, [u.id], delete_if_empty=False
        )
        g_list = await manager.list_groups(ids=[empty_group.id])
        verdict(okay and removed == [u.id] and len(g_list) == 1,
                "Retiré, groupe conservé (n_member=0)",
                f"ok={okay}, removed={removed}, groupe existe={len(g_list) == 1}")
        if g_list:
            verdict(g_list[0].n_member == 0 and g_list[0].is_full is False,
                    "n_member=0, is_full=False",
                    f"n_member={g_list[0].n_member}, is_full={g_list[0].is_full}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 48: remove_from_group (dernier membre, delete_if_empty=True)...")
    try:
        g_to_delete = await manager.create_group(name="À supprimer")
        u = await manager.create_user(
            "mentore", nom="Ephemere", prenom="E", username="ephemere",
            email="ephemere@test.com", telephone="+22999999997",
            filiere="F", mentor_id=mentor.id,
        )
        await manager.add_to_group(g_to_delete.id, [u.id])
        okay, removed = await manager.remove_from_group(
            g_to_delete.id, [u.id], delete_if_empty=True
        )
        g_list = await manager.list_groups(ids=[g_to_delete.id])
        verdict(okay and removed == [u.id] and len(g_list) == 0,
                "Retiré, groupe supprimé",
                f"ok={okay}, removed={removed}, groupe existe={len(g_list) == 1}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 49. group_move_user (nominal + refus + atomicité)
    # ==================================================================
    print("\n🔍 Test 49: group_move_user (nominal)...")
    try:
        g_src = await manager.create_group(name="Source")
        g_dst = await manager.create_group(name="Dest")
        u = await manager.create_user(
            "mentore", nom="Move", prenom="M", username="mover",
            email="mover@test.com", telephone="+22999999996",
            filiere="F", mentor_id=mentor.id,
        )
        await manager.add_to_group(g_src.id, [u.id])
        okay = await manager.group_move_user(
            u.id, from_id=g_src.id, to_id=g_dst.id, delete_source_if_empty=False
        )
        src = (await manager.list_groups(ids=[g_src.id]))[0]
        dst = (await manager.list_groups(ids=[g_dst.id]))[0]
        verdict(okay and u.id not in json.loads(src.mentores_id or "[]")
                and u.id in json.loads(dst.mentores_id or "[]"),
                "User déplacé",
                f"ok={okay}, src={src.mentores_id}, dst={dst.mentores_id}")
        verdict(src.n_member == 0 and dst.n_member == 1,
                "Compteurs à jour",
                f"src.n_member={src.n_member}, dst.n_member={dst.n_member}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 50: group_move_user (refus : from==to, user absent, cible pleine)...")
    try:
        # from == to
        okay = await manager.group_move_user(u.id, from_id=g_dst.id, to_id=g_dst.id)
        verdict(okay is False, "Refus from==to", f"ok={okay}")
        # user absent de la source
        okay = await manager.group_move_user(u.id, from_id=g_src.id, to_id=g_dst.id)
        verdict(okay is False, "Refus user absent de la source", f"ok={okay}")
        # cible pleine
        await manager.add_to_group(g_src.id, [u.id])
        from kplonmi.configs.config import MAX_GROUP
        fillers = []
        for i in range(MAX_GROUP):
            fu = await manager.create_user(
                "mentore", nom=f"Fill{i}", prenom="F",
                username=f"movfill{i}", email=f"movfill{i}@test.com",
                telephone=f"+2298000{i:04d}", filiere="F", mentor_id=mentor.id,
            )
            if fu:
                fillers.append(fu.id)
        await manager.add_to_group(g_dst.id, fillers)
        # g_dst contient 1 (u) + MAX_GROUP-1 (fillers acceptés) = plein
        dst_full = (await manager.list_groups(ids=[g_dst.id]))[0]
        if dst_full.is_full:
            okay = await manager.group_move_user(u.id, from_id=g_src.id, to_id=g_dst.id)
            verdict(okay is False, "Refus cible pleine", f"ok={okay}")
        else:
            print(f"   ⚠️  Cible non pleine ({dst_full.n_member}/{MAX_GROUP}), test sauté")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 51. delete_user (admin, mentor avec mentorés, mentoré)
    # ==================================================================
    print("\n🔍 Test 51: delete_user (admin refusé)...")
    try:
        okay = await manager.delete_user(admin)
        verdict(okay is False, "Refus : admin", f"ok={okay}")
        still = await manager.list_user(acount_type=AcountType.ADMIN)
        verdict(len(still) == 1, "Admin toujours présent", f"{len(still)} admin(s)")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 52: delete_user (mentor avec mentorés refusé)...")
    try:
        okay = await manager.delete_user(mentor)
        verdict(okay is False, "Refus : mentor avec mentorés", f"ok={okay}")
        still = await manager.list_user(id=mentor.id)
        verdict(len(still) == 1, "Mentor toujours présent", f"{len(still)} trouvé(s)")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 53: delete_user (mentoré supprimé)...")
    try:
        u = await manager.create_user(
            "mentore", nom="Del", prenom="Me", username="deleteme",
            email="deleteme@test.com", telephone="+22999999995",
            filiere="F", mentor_id=mentor.id,
        )
        okay = await manager.delete_user(u)
        still = await manager.list_user(id=u.id)
        verdict(okay and len(still) == 0, "Mentoré supprimé",
                f"ok={okay}, trouvé={len(still)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 54. delete_group / delete_message / delete_conversation / delete_hub_doc
    # ==================================================================
    print("\n🔍 Test 54: delete_group...")
    try:
        tmp_g = await manager.create_group(name="Temp")
        okay = await manager.delete_group(tmp_g)
        still = await manager.list_groups(ids=[tmp_g.id])
        verdict(okay and len(still) == 0, "Groupe supprimé",
                f"ok={okay}, trouvé={len(still)}")
        # Delete avec None
        verdict(await manager.delete_group(None) is False,
                "Refus groupe None", "accepté")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 55: delete_message...")
    try:
        conv2 = await manager.create_conversation(sender_id=admin.id, receiver_id=mentor.id)
        m = await manager.create_message(
            content="À supprimer", source=MessageSource.USER,
            conversation_id=conv2.id,
        )
        okay = await manager.delete_message(m)
        still = await manager.list_messages(ids=[m.id])
        verdict(okay and len(still) == 0, "Message supprimé",
                f"ok={okay}, trouvé={len(still)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 56: delete_conversation (cascade messages)...")
    try:
        conv3 = await manager.create_conversation(sender_id=admin.id, receiver_id=mentor.id)
        m1 = await manager.create_message(
            content="m1", source=MessageSource.USER, conversation_id=conv3.id
        )
        m2 = await manager.create_message(
            content="m2", source=MessageSource.USER, conversation_id=conv3.id
        )
        okay = await manager.delete_conversation(conv3)
        convs = await manager.list_conversation(ids=[conv3.id])
        msgs = await manager.list_messages(ids=[m1.id, m2.id])
        verdict(okay and len(convs) == 0 and len(msgs) == 0,
                "Conversation supprimée, messages en cascade",
                f"ok={okay}, convs={len(convs)}, msgs={len(msgs)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 57: delete_hub_doc...")
    try:
        hd = await manager.create_hub_docs(
            path="tmp.pdf", source=HubDocSource.PUBLIC, sender_id=admin.id
        )
        okay = await manager.delete_hub_doc(hd)
        still = await manager.list_hub_docs(ids=[hd.id])
        verdict(okay and len(still) == 0, "HubDoc supprimé",
                f"ok={okay}, trouvé={len(still)}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 58. Session externe : partage entre deux appels, atomicité
    # ==================================================================
    print("\n🔍 Test 58: session externe partagée (add_to_group + add_mentor_to_group)...")
    try:
        sg = await manager.create_group(name="Shared")
        u = await manager.create_user(
            "mentore", nom="Sh", prenom="A", username="shared_u",
            email="shared_u@test.com", telephone="+22999999994",
            filiere="F", mentor_id=mentor.id,
        )
        async with manager.get_session() as sess:
            ok1, _ = await manager.add_to_group(sg.id, [u.id], session=sess)
            ok2 = await manager.add_mentor_to_group(sg.id, mentor.id, session=sess)
            # Rien n'est encore commité en dehors de cette session
            external_check = await manager.list_groups(ids=[sg.id])
            g_ext = external_check[0]
            verdict(ok1 and ok2,
                    "Les deux appels renvoient True", f"ok1={ok1}, ok2={ok2}")
            verdict(g_ext.mentor_id is None or g_ext.n_member == 0,
                    "Pas encore visible hors session (attendu : pas commit)",
                    f"mentor_id={g_ext.mentor_id}, n_member={g_ext.n_member}")
            await sess.commit()
        # Après commit de la session externe
        g_final = (await manager.list_groups(ids=[sg.id]))[0]
        verdict(g_final.mentor_id == mentor.id and g_final.n_member == 1,
                "Commit effectif",
                f"mentor_id={g_final.mentor_id}, n_member={g_final.n_member}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 59: session externe partagée + rollback annule tout...")
    try:
        rg = await manager.create_group(name="Rollback")
        rb_mentor = await manager.create_user(
            "mentor", nom="Rb", prenom="M", username="rb_mentor",
            email="rb_mentor@test.com", telephone="+22999999990", filiere="F",
        )
        u = await manager.create_user(
            "mentore", nom="Rb", prenom="K", username="rb_u",
            email="rb_u@test.com", telephone="+22999999993",
            filiere="F", mentor_id=mentor.id,
        )
        async with manager.get_session() as sess:
            await manager.add_to_group(rg.id, [u.id], session=sess)
            await manager.add_mentor_to_group(rg.id, rb_mentor.id, session=sess)
            await sess.rollback()
        g_after = (await manager.list_groups(ids=[rg.id]))[0]
        verdict(g_after.n_member == 0 and g_after.mentor_id is None,
                "Rollback a bien annulé les deux opérations",
                f"n_member={g_after.n_member}, mentor_id={g_after.mentor_id}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 60. list_available_mentor
    # ==================================================================
    print("\n🔍 Test 60: list_available_mentor...")
    try:
        avail = await manager.list_available_mentor()
        print(f"   Résultat: {avail}")
        if avail is not None:
            # Les mentors avec au moins un groupe non plein doivent apparaître
            # avec rest > 0 et rest <= MAX_GROUP
            from kplonmi.configs.config import MAX_GROUP
            for mid, info in avail.items():
                v = (info["rest"] > 0 and info["rest"] <= MAX_GROUP
                     and info["max_per_group"] == MAX_GROUP)
                if not v:
                    print(f"   ❌ Incohérence pour mentor {mid}: {info}")
                    break
            else:
                print(f"   ✅ {len(avail)} mentor(s) disponible(s), infos cohérentes")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    print("\n🔍 Test 61: list_mentores_groups_without_mentor...")
    try:
        # group2 n'a pas de mentor initialement (on l'a créé sans mentor).
        # Mais on lui a attribué mentor via add_mentor_to_group (Test 44) → il en a un.
        # On crée un groupe orphelin exprès.
        orphan = await manager.create_group(name="Orphan")
        orphan_mentor = await manager.create_user(
            "mentor", nom="Or", prenom="M", username="orphan_mentor",
            email="orphan_mentor@test.com", telephone="+22999999991", filiere="F",
        )
        res1 = await manager.list_mentores_groups_without_mentor(include_full=False)
        ids1 = [g.id for g in res1]
        verdict(orphan.id in ids1, "Groupe orphelin listé", f"{ids1}")
        # Après ajout d'un mentor → ne doit plus apparaître
        await manager.add_mentor_to_group(orphan.id, orphan_mentor.id, replace_mentor=False)
        res2 = await manager.list_mentores_groups_without_mentor(include_full=False)
        ids2 = [g.id for g in res2]
        verdict(orphan.id not in ids2, "Plus orphelin après assignation", f"{ids2}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")

    # ==================================================================
    # 62. Limite de groupes par mentor (MAX_GROUPS_PER_MENTOR, défaut 1)
    # ==================================================================
    print("\n🔍 Test 62: un 2e groupe pour le même mentor → MentorGroupLimitError...")
    try:
        second = await manager.create_group(name="Second groupe")
        try:
            await manager.add_mentor_to_group(second.id, orphan_mentor.id)
            print("   ❌ accepté : le mentor a déjà un groupe")
        except MentorGroupLimitError as e:
            print(f"   ✅ MentorGroupLimitError levée: {e}")
    except Exception as e:
        print(f"   ❌ Exception: {type(e).__name__}: {e}")
    
    # ------------------------------------------------------------------
    # Nettoyage
    # ------------------------------------------------------------------
    print("\n🧹 Nettoyage...")
    try:
        await manager.engine.dispose()
    except Exception as e:
        print(f"   ⚠️  dispose: {type(e).__name__}: {e}")
    try:
        os.unlink(db_path)
        print(f"   ✅ Base supprimée: {db_path}")
    except Exception as e:
        print(f"   ⚠️  unlink: {type(e).__name__}: {e}")

    print("\n" + "=" * 60)
    print("✅ FIN DES TESTS — vérifie les ⚠️  et ❌ ci-dessus")
    print("=" * 60)
    return True
    

if __name__ == "__main__":
    import asyncio, nest_asyncio
    nest_asyncio.apply()
    asyncio.run(test_db_manager())