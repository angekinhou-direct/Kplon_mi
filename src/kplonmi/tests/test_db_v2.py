#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:09:11 2026

@author: hounsousamuel
"""

"""
Tests DB : erreurs nommées, conversations d'un utilisateur, envoi de messages,
règles d'accès, placement automatique des groupes, questionnaires anonymes.

Lance :  pytest test_db_v2.py -v
"""

import json
import pytest
from sqlalchemy import text

import kplonmi.managers.db_manager as db_manager_module
from kplonmi.configs.config import MAX_GROUP, MAX_GROUPS_PER_MENTOR
from kplonmi.managers.models import (
    AcountType, CommunityType, MessageSource, Group, Questions, HubDocSource,
)
from kplonmi.managers.db_errors import (
    DBError, DuplicateObject, AdminAlreadyExists, EmptyKwargsError, MissingFieldError,
    UnknownFieldError, InvalidFieldTypeError, ImmutableFieldError, MentorNotFoundError,
    MentorLinkNotAllowedError, InvalidArgumentTypeError, InvalidMessageError,
    InvalidGroupError, GroupCapacityError, InvalidConversationError, UserNotFoundError,
    GroupNotFoundError, ConversationNotFoundError, NotInConversationError, NotInGroupError,
    GroupFullError, MentorGroupLimitError, QuestionNotFoundError,
    InvalidQuestionError, InvalidResponseError, QuestionClosedError, AlreadyRespondedError,
    InvalidReferenceError, ObjectInUseError, ConstraintViolationError,
    AdminOnlyError, NotOwnerError, AdminProtectedError, ConversationClosedError, HubDocNotFoundError,
)


# ======================================================================
# Erreurs nommées
# ======================================================================

class TestNamedErrors:

    async def test_duplicate_has_field(self, manager, mk_user):
        u = await mk_user("mentor")
        with pytest.raises(DuplicateObject) as ei:
            await manager.create_user(
                "mentore", nom="a", prenom="b", username=u.username,
                email="x@x.com", telephone="+22900001111", filiere="GL",
            )
        assert ei.value.context["field"] == "username"
        assert isinstance(ei.value, DBError)

    async def test_duplicate_on_update(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        with pytest.raises(DuplicateObject) as ei:
            await manager.update_user(b, email=a.email)
        assert ei.value.context["field"] == "email"

    async def test_admin_already_exists(self, manager, mk_user):
        await mk_user("admin")
        with pytest.raises(AdminAlreadyExists):
            await manager.create_user(
                "admin", nom="a", prenom="b", username="adm2",
                email="adm2@x.com", telephone="+22900002222", filiere="GL",
            )

    async def test_empty_kwargs(self, manager, mk_user):
        u = await mk_user()
        with pytest.raises(EmptyKwargsError):
            await manager.update_user(u)

    async def test_missing_unknown_type_fields(self, manager):
        with pytest.raises(MissingFieldError) as ei:
            await manager.create_user("mentore", nom="x")
        assert "field" in ei.value.context
        with pytest.raises(UnknownFieldError):
            await manager.create_user(
                "mentore", nom="a", prenom="b", username="z", email="z@z.com",
                telephone="+229000", filiere="GL", inexistant=1,
            )
        with pytest.raises(InvalidFieldTypeError):
            await manager.create_user(
                "mentore", nom=123, prenom="b", username="z", email="z@z.com",
                telephone="+229000", filiere="GL",
            )

    async def test_immutable_field(self, manager, mk_user):
        u = await mk_user()
        with pytest.raises(ImmutableFieldError):
            await manager.update_user(u, acount_type=AcountType.ADMIN)

    async def test_mentor_link_errors(self, manager, mk_user):
        mentor, mentore = await mk_user("mentor"), await mk_user("mentore")
        with pytest.raises(MentorNotFoundError):
            await manager.update_user(mentore, mentor_id=999999)
        with pytest.raises(MentorNotFoundError):
            await manager.update_user(mentore, mentor_id=mentore.id)   # un mentoré n'est pas un mentor
        with pytest.raises(MentorLinkNotAllowedError):
            await manager.update_user(mentor, mentor_id=mentor.id)

    async def test_compat_value_error_and_type_error(self, manager, mk_user):
        """Les anciens `except ValueError / TypeError` continuent de marcher."""
        u = await mk_user()
        with pytest.raises(ValueError):
            await manager.update_user(u, acount_type=AcountType.ADMIN)
        with pytest.raises(TypeError):
            await manager.list_user(acount_type="admin")
        with pytest.raises(InvalidArgumentTypeError) as ei:
            await manager.list_user(plan="free")
        assert ei.value.context["param"] == "plan"

    async def test_message_group_conversation_validation(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        with pytest.raises(InvalidMessageError):
            await manager.create_message(content="x", source=MessageSource.USER)  # sans conversation_id
        with pytest.raises(InvalidGroupError):
            await manager.create_group(name="g", is_community=True)               # sans community_type
        with pytest.raises(GroupCapacityError):
            await manager.create_group(name="g", n_member=MAX_GROUP + 1)
        with pytest.raises(InvalidConversationError):
            await manager.create_conversation(sender_id=a.id, receiver_id=a.id)

    async def test_codes(self):
        assert UserNotFoundError().code == "UserNotFoundError"
        assert str(NotInGroupError()) == "Vous n'avez pas accès à ce groupe."


# ======================================================================
# Clés étrangères : erreurs nommées (plus de None silencieux)
# ======================================================================

class TestForeignKeyErrors:

    async def test_create_with_unknown_reference(self, manager, mk_user):
        u = await mk_user()
        with pytest.raises(InvalidReferenceError):
            await manager.create_message(
                content="x", source=MessageSource.USER, conversation_id=987654, sender_id=u.id)
        with pytest.raises(InvalidReferenceError):
            await manager.create_message(
                content="x", source=MessageSource.USER, conversation_id=1, sender_id=987654)

    async def test_update_with_unknown_reference(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with pytest.raises(InvalidReferenceError):
            await manager.update_conversation(conv, receiver_id=987654)

    async def test_delete_object_still_referenced(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        with pytest.raises(ObjectInUseError):
            await manager._delete_object(a)        # la conversation pointe encore vers a

    async def test_is_a_value_error_and_has_clean_message(self, manager):
        with pytest.raises(ValueError) as ei:      # compat : c'est aussi un ValueError
            await manager.create_message(
                content="x", source=MessageSource.GROUP, group_id=987654)
        assert ei.value.code == "InvalidReferenceError"
        assert "FOREIGN KEY" not in str(ei.value) and "sqlite" not in str(ei.value).lower()
        assert isinstance(ei.value, ConstraintViolationError)

    async def test_session_still_usable_after_error(self, manager, mk_user):
        """Après une erreur, la base reste saine : on peut continuer à écrire."""
        a, b = await mk_user(), await mk_user()
        with pytest.raises(InvalidReferenceError):
            await manager.create_message(
                content="x", source=MessageSource.USER, conversation_id=987654)
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        assert (await manager.send_conversation_message(conv.id, a.id, "ok")).id


class TestUserHasNoGroupIdColumn:

    async def test_group_id_removed_from_user(self, manager, mk_user):
        from kplonmi.managers.models import KplonmiUser
        assert "group_id" not in KplonmiUser.model_fields
        u = await mk_user("mentore")
        with pytest.raises(UnknownFieldError):                      # plus un champ valide
            await manager.update_user(u, group_id="[1]")
        from kplonmi.utils.models_utils import dump_user
        assert "group_id" not in dump_user(u)

    async def test_user_groups_come_from_group_side(self, manager, mk_user):
        """La liste des groupes d'un user = côté groupe (source de vérité unique)."""
        for g in await manager.list_groups(limit=None, is_community=False):
            await manager.delete_group(g)
        a = await mk_user("mentore")
        g = await manager.create_group(name="G", mentores_id=json.dumps([a.id]), n_member=1)
        assert [x.id for x in await manager.list_groups(user_ids=[a.id])] == [g.id]


# ======================================================================
# Conversations d'un utilisateur + envoi
# ======================================================================

class TestUserConversations:

    async def test_list_by_user_either_side_and_order(self, manager, mk_user):
        a, b, c = await mk_user(), await mk_user(), await mk_user()
        c1 = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        c2 = await manager.create_conversation(sender_id=c.id, receiver_id=a.id)
        await manager.create_conversation(sender_id=b.id, receiver_id=c.id)

        ids = {x.id for x in await manager.list_user_conversations(a.id)}
        assert ids == {c1.id, c2.id}                      # a est sender de l'une, receiver de l'autre

        # un message dans c1 la remonte en tête (activité récente d'abord)
        await manager.send_conversation_message(c1.id, a.id, "salut")
        ordered = await manager.list_user_conversations(a.id)
        assert ordered[0].id == c1.id

    async def test_list_unknown_user(self, manager):
        with pytest.raises(UserNotFoundError):
            await manager.list_user_conversations(987654)

    async def test_find_between_both_directions(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        assert (await manager.find_conversation_between(b.id, a.id)).id == conv.id
        assert (await manager.find_conversation_between(a.id, b.id)).id == conv.id
        c = await mk_user()
        assert await manager.find_conversation_between(a.id, c.id) is None

    async def test_send_conversation_message(self, manager, mk_user):
        a, b, outsider = await mk_user(), await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        msg = await manager.send_conversation_message(conv.id, b.id, "  bonjour  ")
        assert msg.content == "bonjour" and msg.sender_id == b.id
        assert json.loads(msg.receiver_id) == [a.id]
        assert msg.source == MessageSource.USER

        with pytest.raises(NotInConversationError):
            await manager.send_conversation_message(conv.id, outsider.id, "intrus")
        with pytest.raises(ConversationNotFoundError):
            await manager.send_conversation_message(999999, a.id, "x")
        with pytest.raises(InvalidMessageError):
            await manager.send_conversation_message(conv.id, a.id, "   ")
        with pytest.raises(InvalidMessageError):
            await manager.send_conversation_message(conv.id, a.id, "   ")
        long_msg = await manager.send_conversation_message(conv.id, a.id, "x" * 5000)
        assert len(long_msg.content) == 5000        # pas de limite en base : le plafond est celui du WebSocket


# ======================================================================
# Groupes : accès, communautés, messages système
# ======================================================================

class TestGroupsAccess:

    async def test_member_rules(self, manager, mk_user):
        mentor, m1, outsider = await mk_user("mentor"), await mk_user(), await mk_user()
        g = await manager.create_group(
            name="G", mentor_id=mentor.id, mentores_id=json.dumps([m1.id]), n_member=1)
        assert (await manager.get_group_for_user(g.id, m1.id)).id == g.id
        assert (await manager.get_group_for_user(g.id, mentor.id)).id == g.id
        with pytest.raises(NotInGroupError):
            await manager.get_group_for_user(g.id, outsider.id)
        with pytest.raises(GroupNotFoundError):
            await manager.get_group_for_user(999999, m1.id)
        with pytest.raises(UserNotFoundError):
            await manager.get_group_for_user(g.id, 999999)

    async def test_send_group_message_and_receivers(self, manager, mk_user):
        mentor, m1, m2 = await mk_user("mentor"), await mk_user(), await mk_user()
        g = await manager.create_group(
            name="G2", mentor_id=mentor.id, mentores_id=json.dumps([m1.id, m2.id]), n_member=2)
        msg = await manager.send_group_message(g.id, m1.id, "coucou")
        assert msg.source == MessageSource.GROUP and msg.group_id == g.id
        assert sorted(json.loads(msg.receiver_id)) == sorted([m2.id, mentor.id])

    async def test_community_rules(self, manager, mk_user):
        mentor, mentore, admin = await mk_user("mentor"), await mk_user("mentore"), await mk_user("admin")
        com_mentors = await manager.create_group(
            name="Mentors", is_community=True, community_type=CommunityType.MENTORS)
        com_mentores = await manager.create_group(
            name="Bacheliers", is_community=True, community_type=CommunityType.MENTORES)

        assert (await manager.send_group_message(com_mentors.id, mentor.id, "entre mentors")).id
        with pytest.raises(NotInGroupError):
            await manager.send_group_message(com_mentors.id, mentore.id, "pas pour moi")
        assert (await manager.send_group_message(com_mentores.id, mentore.id, "entre bacheliers")).id
        with pytest.raises(NotInGroupError):      # « les mentors n'y ont pas accès, sauf décision contraire »
            await manager.send_group_message(com_mentores.id, mentor.id, "x")
        assert (await manager.send_group_message(com_mentores.id, admin.id, "modération")).id  # admin partout

        ids = await manager.group_recipient_ids(com_mentors, exclude_id=mentor.id)
        assert mentor.id not in ids and mentore.id not in ids and admin.id in ids

    async def test_community_not_capped_at_max_group(self, manager, mk_user):
        com = await manager.create_group(
            name="Com", is_community=True, community_type=CommunityType.MENTORES)
        users = [await mk_user() for _ in range(MAX_GROUP + 2)]
        ok, added = await manager.add_to_group(id=com.id, user_id=[u.id for u in users])
        assert ok and len(added) == MAX_GROUP + 2
        g = (await manager.list_groups(ids=[com.id]))[0]
        assert g.is_full is False

    async def test_system_message_and_mentor_welcome(self, manager, mk_user):
        mentor, m1 = await mk_user("mentor"), await mk_user()
        g = await manager.create_group(name="G3", mentores_id=json.dumps([m1.id]), n_member=1)
        msg = await manager.announce_mentor_arrival(g.id, mentor.id)
        assert mentor.username in msg.content          # username (anonymat), plus le nom réel
        assert mentor.nom not in msg.content
        assert json.loads(msg.receiver_id) == [m1.id]
        with pytest.raises(GroupNotFoundError):
            await manager.post_system_message(999999, "x")

    async def test_json_membership_no_false_positive(self, manager, mk_user):
        """L'id 1 ne doit pas « trouver » un groupe qui contient 11 ou 21."""
        g = await manager.create_group(name="J", mentores_id=json.dumps([11, 21]), n_member=2)
        assert g.id not in [x.id for x in await manager.list_groups(user_ids=[1])]
        assert g.id in [x.id for x in await manager.list_groups(user_ids=[11])]
        assert g.id in [x.id for x in await manager.list_groups(user_ids=[21])]


# ======================================================================
# Règles de groupes : capacité, rôles, limite de groupes par mentor
# ======================================================================

class TestGroupRules:
    """Règles serveur : capacité, rôles admis, limite de groupes par mentor."""

    async def _clean_groups(self, manager):
        for g in await manager.list_groups(limit=None, is_community=False):
            await manager.delete_group(g)

    async def test_group_full_error(self, manager, mk_user):
        g = await manager.create_group(name="Plein")
        users = [await mk_user() for _ in range(MAX_GROUP + 1)]
        ok, added = await manager.add_to_group(id=g.id, user_id=[u.id for u in users[:MAX_GROUP]])
        assert ok and len(added) == MAX_GROUP
        with pytest.raises(GroupFullError) as ei:
            await manager.add_to_group(id=g.id, user_id=[users[MAX_GROUP].id])
        assert ei.value.context["group_id"] == g.id
        assert (await manager.list_groups(ids=[g.id]))[0].n_member == MAX_GROUP

    async def test_partial_add_keeps_what_fits(self, manager, mk_user):
        g = await manager.create_group(name="Presque")
        users = [await mk_user() for _ in range(MAX_GROUP + 2)]
        ok, added = await manager.add_to_group(id=g.id, user_id=[u.id for u in users])
        assert ok and len(added) == MAX_GROUP                  # les premiers entrent, les autres non

    async def test_only_bachelors_become_members(self, manager, mk_user):
        g = await manager.create_group(name="Roles")
        mentor, admin, student = await mk_user("mentor"), await mk_user("admin"), await mk_user("mentore")
        ok, added = await manager.add_to_group(id=g.id, user_id=[mentor.id, admin.id, student.id])
        assert ok and added == [student.id]

    async def test_bachelor_can_be_in_several_groups(self, manager, mk_user):
        a = await mk_user("mentore")
        g1, g2 = await manager.create_group(name="A"), await manager.create_group(name="B")
        assert (await manager.add_to_group(id=g1.id, user_id=[a.id]))[0] is True
        assert (await manager.add_to_group(id=g2.id, user_id=[a.id]))[0] is True
        ids = {g.id for g in await manager.list_groups(user_ids=[a.id])}
        assert {g1.id, g2.id} <= ids                              # pas de limite côté bachelier

    async def test_community_role_rules_in_add_to_group(self, manager, mk_user):
        com = await manager.create_group(
            name="Com", is_community=True, community_type=CommunityType.MENTORS)
        mentor, student = await mk_user("mentor"), await mk_user("mentore")
        ok, added = await manager.add_to_group(id=com.id, user_id=[mentor.id, student.id])
        assert ok and added == [mentor.id]

    async def test_mentor_group_limit_on_add_mentor(self, manager, mk_user):
        mentor = await mk_user("mentor")
        g1, g2 = await manager.create_group(name="1"), await manager.create_group(name="2")
        assert await manager.add_mentor_to_group(id=g1.id, mentor_id=mentor.id) is True
        assert await manager.add_mentor_to_group(id=g1.id, mentor_id=mentor.id) is True   # idempotent
        with pytest.raises(MentorGroupLimitError) as ei:
            await manager.add_mentor_to_group(id=g2.id, mentor_id=mentor.id)
        assert ei.value.context["mentor_id"] == mentor.id
        assert (await manager.list_groups(ids=[g2.id]))[0].mentor_id is None

    async def test_mentor_group_limit_on_create_group(self, manager, mk_user):
        mentor = await mk_user("mentor")
        await manager.create_group(name="1", mentor_id=mentor.id)
        with pytest.raises(MentorGroupLimitError):
            await manager.create_group(name="2", mentor_id=mentor.id)

    async def test_limit_is_configurable(self, manager, mk_user, monkeypatch):
        monkeypatch.setattr(db_manager_module, "MAX_GROUPS_PER_MENTOR", 2)
        mentor = await mk_user("mentor")
        await manager.create_group(name="1", mentor_id=mentor.id)
        await manager.create_group(name="2", mentor_id=mentor.id)
        with pytest.raises(MentorGroupLimitError):
            await manager.create_group(name="3", mentor_id=mentor.id)

    async def test_communities_do_not_count_for_the_limit(self, manager, mk_user):
        mentor = await mk_user("mentor")
        com = await manager.create_group(
            name="Com", is_community=True, community_type=CommunityType.MENTORS)
        g = await manager.create_group(name="Mentorat")
        assert await manager.add_mentor_to_group(id=com.id, mentor_id=mentor.id) is True
        assert await manager.add_mentor_to_group(id=g.id, mentor_id=mentor.id) is True

    async def test_replacing_a_mentor_frees_the_old_one(self, manager, mk_user):
        old, new = await mk_user("mentor"), await mk_user("mentor")
        g1 = await manager.create_group(name="1", mentor_id=old.id)
        assert await manager.add_mentor_to_group(id=g1.id, mentor_id=new.id, replace_mentor=True) is True
        g2 = await manager.create_group(name="2", mentor_id=old.id)      # l'ancien est libre de nouveau
        assert g2.mentor_id == old.id


class TestMessageCatchUp:

    async def test_after_id_returns_only_newer_in_order(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        m1 = await manager.send_conversation_message(conv.id, a.id, "un")
        m2 = await manager.send_conversation_message(conv.id, b.id, "deux")
        m3 = await manager.send_conversation_message(conv.id, a.id, "trois")
        newer = await manager.list_messages(conversation_ids=[conv.id], after_id=m1.id)
        assert [m.content for m in newer] == ["deux", "trois"]
        assert await manager.list_messages(conversation_ids=[conv.id], after_id=m3.id) == []
        assert [m.id for m in await manager.list_messages(conversation_ids=[conv.id])] == [m1.id, m2.id, m3.id]

    async def test_system_message_sender_is_always_none(self, manager, mk_user):
        await mk_user("admin")                                   # même avec un admin présent
        g = await manager.create_group(name="Sys")
        msg = await manager.post_system_message(g.id, "Bienvenue")
        assert msg.sender_id is None


# ======================================================================
# Questionnaires et réponses anonymes
# ======================================================================

Q_CONTENT = json.dumps({"items": [{"id": "q1", "text": "Note ?", "kind": "rating"}]})


class TestQuestions:

    async def _group_with(self, manager, mk_user, n=3):
        members = [await mk_user() for _ in range(n)]
        g = await manager.create_group(
            name="Q", mentores_id=json.dumps([m.id for m in members]), n_member=n)
        return g, members

    async def test_create_and_errors(self, manager, mk_user):
        owner = await mk_user("admin")
        q = await manager.create_question(owner.id, Q_CONTENT, title="Mensuel", period="2026-11")
        assert q.id and q.is_open
        with pytest.raises(InvalidQuestionError):
            await manager.create_question(owner.id, "pas du json")
        with pytest.raises(InvalidQuestionError):
            await manager.create_question(owner.id, "[1,2]")
        with pytest.raises(UserNotFoundError):
            await manager.create_question(999999, Q_CONTENT)
        with pytest.raises(GroupNotFoundError):
            await manager.create_question(owner.id, Q_CONTENT, group_id=999999)

    async def test_submit_rules(self, manager, mk_user):
        owner = await mk_user("admin")
        g, members = await self._group_with(manager, mk_user)
        q = await manager.create_question(owner.id, Q_CONTENT, group_id=g.id)
        body = json.dumps({"answers": {"q1": 4}})

        r = await manager.submit_response(q.id, members[0].id, body)
        assert r.id and r.question_id == q.id
        assert await manager.has_responded(q.id, members[0].id) is True
        assert await manager.has_responded(q.id, members[1].id) is False
        with pytest.raises(AlreadyRespondedError):
            await manager.submit_response(q.id, members[0].id, body)
        with pytest.raises(NotInGroupError):                       # hors du groupe visé
            await manager.submit_response(q.id, (await mk_user()).id, body)
        mentor = await mk_user("mentor")
        with pytest.raises(NotInGroupError):                       # un mentor ne note pas son propre suivi
            await manager.submit_response(q.id, mentor.id, body)
        with pytest.raises(InvalidResponseError):
            await manager.submit_response(q.id, members[1].id, "n'importe quoi")
        with pytest.raises(QuestionNotFoundError):
            await manager.submit_response(999999, members[1].id, body)

        await manager.close_question(q.id)
        with pytest.raises(QuestionClosedError):
            await manager.submit_response(q.id, members[1].id, body)

    async def test_anonymity_by_storage(self, manager, mk_user):
        owner = await mk_user("admin")
        g, members = await self._group_with(manager, mk_user, n=2)
        q = await manager.create_question(owner.id, Q_CONTENT, group_id=g.id, period="2026-11")
        for m in members:
            await manager.submit_response(q.id, m.id, json.dumps({"answers": {"q1": 5}}))

        async with manager.get_session() as s:
            cols = [r[1] for r in (await s.execute(text("PRAGMA table_info(reponse)"))).all()]
            assert not {"user_id", "sender_id", "respondent_id", "created_at", "updated_at"} & set(cols)
            ddl = (await s.execute(text(
                "SELECT sql FROM sqlite_master WHERE name='question_participant'"))).scalar()
            assert "WITHOUT ROWID" in ddl.upper()                  # pas d'ordre d'insertion conservé
            period = (await s.execute(text(
                f"SELECT period FROM reponse WHERE question_id={q.id} LIMIT 1"))).scalar()
            assert period == "2026-11"                              # date grossière (mois) seulement
        assert await manager.count_responses(q.id) == 2
        assert len(await manager.list_response_contents(q.id)) == 2

    async def test_delete_cascades(self, manager, mk_user):
        owner = await mk_user("admin")
        g, members = await self._group_with(manager, mk_user, n=1)
        q = await manager.create_question(owner.id, Q_CONTENT, group_id=g.id)
        await manager.submit_response(q.id, members[0].id, json.dumps({"answers": {"q1": 3}}))
        assert await manager.delete_question(q) is True
        assert await manager.count_responses(q.id) == 0
        assert await manager.has_responded(q.id, members[0].id) is False

if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))


# ======================================================================
# Départs et suppressions
# ======================================================================

class TestLeaveAndDelete:

    async def test_conversation_leave_then_purge(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        conv = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        await manager.send_conversation_message(conv.id, a.id, "salut")
        await manager.create_message(
            content="", source=MessageSource.USER, conversation_id=conv.id,
            sender_id=a.id, is_file=True, path="doc.pdf")

        purged, files = await manager.leave_conversation(conv.id, a.id)
        assert purged is False and files == []
        assert conv.id not in [c.id for c in await manager.list_user_conversations(a.id)]
        assert conv.id in [c.id for c in await manager.list_user_conversations(b.id)]   # b relit
        with pytest.raises(ConversationClosedError):
            await manager.send_conversation_message(conv.id, b.id, "tu es là ?")
        with pytest.raises(NotInConversationError):
            await manager.send_conversation_message(conv.id, a.id, "x")
        assert await manager.find_conversation_between(a.id, b.id) is None   # fermée : une nouvelle pourra s'ouvrir

        purged, files = await manager.leave_conversation(conv.id, b.id)
        assert purged is True and files == [("conv_group_doc", "doc.pdf")]
        assert await manager.list_conversation(ids=[conv.id]) == []
        assert await manager.list_messages(conversation_ids=[conv.id]) == []

    async def test_new_conversation_after_one_left(self, manager, mk_user):
        a, b = await mk_user(), await mk_user()
        old = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        await manager.leave_conversation(old.id, a.id)
        new = await manager.create_conversation(sender_id=a.id, receiver_id=b.id)
        assert new.id != old.id
        assert (await manager.send_conversation_message(new.id, a.id, "reprise")).id

    async def test_leave_group_rules(self, manager, mk_user):
        mentor, m1, m2, outsider = await mk_user("mentor"), await mk_user(), await mk_user(), await mk_user()
        g = await manager.create_group(
            name="Q", mentor_id=mentor.id, mentores_id=json.dumps([m1.id, m2.id]), n_member=2)
        await manager.leave_group(g.id, m1.id)
        g2 = (await manager.list_groups(ids=[g.id]))[0]
        assert json.loads(g2.mentores_id) == [m2.id] and g2.n_member == 1 and g2.is_full is False
        with pytest.raises(NotInGroupError):
            await manager.leave_group(g.id, outsider.id)
        await manager.leave_group(g.id, mentor.id)                # le mentor part : groupe sans mentor
        g3 = (await manager.list_groups(ids=[g.id]))[0]
        assert g3.mentor_id is None
        msgs = await manager.list_messages(group_ids=[g.id])
        assert any(m.sender_id is None and "mentor" in m.content for m in msgs)
        com = await manager.create_group(name="C", is_community=True, community_type=CommunityType.OPEN)
        with pytest.raises(InvalidGroupError):
            await manager.leave_group(com.id, m2.id)
        with pytest.raises(GroupNotFoundError):
            await manager.leave_group(999999, m2.id)

    async def test_delete_group_admin_only(self, manager, mk_user):
        admin, m1 = await mk_user("admin"), await mk_user("mentore")
        g = await manager.create_group(name="Del", mentores_id=json.dumps([m1.id]), n_member=1)
        await manager.send_group_message(g.id, m1.id, "bonjour")
        await manager.create_message(content="", source=MessageSource.GROUP, group_id=g.id,
                                     sender_id=m1.id, is_file=True, path="a.pdf")
        await manager.create_hub_docs(path="hub.pdf", source=HubDocSource.GROUP, sender_id=m1.id, group_id=g.id)
        q = await manager.create_question(admin.id, Q_CONTENT, group_id=g.id)

        with pytest.raises(AdminOnlyError):
            await manager.delete_group_as(m1.id, g.id)
        files = await manager.delete_group_as(admin.id, g.id)
        assert sorted(files) == [("conv_group_doc", "a.pdf"), ("group_hub", "hub.pdf")]
        assert await manager.list_groups(ids=[g.id]) == []
        assert await manager.list_messages(group_ids=[g.id]) == []
        q2 = (await manager.list_questions(ids=[q.id]))[0]
        assert q2.group_id is None and q2.is_open is False          # résultats conservés
        with pytest.raises(GroupNotFoundError):
            await manager.delete_group_as(admin.id, g.id)

    async def test_delete_community(self, manager, mk_user):
        admin = await mk_user("admin")
        com = await manager.create_group(name="Com", is_community=True, community_type=CommunityType.MENTORS)
        await manager.delete_group_as(admin.id, com.id)
        assert await manager.list_groups(ids=[com.id]) == []

    async def test_delete_hub_doc_owner_or_admin(self, manager, mk_user):
        admin, owner, other = await mk_user("admin"), await mk_user(), await mk_user()
        d1 = await manager.create_hub_docs(path="p.pdf", source=HubDocSource.PUBLIC, sender_id=owner.id)
        with pytest.raises(NotOwnerError):
            await manager.delete_hub_doc_as(other.id, d1.id)
        assert await manager.delete_hub_doc_as(owner.id, d1.id) == [("public_hub", "p.pdf")]
        d2 = await manager.create_hub_docs(path="q.pdf", source=HubDocSource.PUBLIC, sender_id=owner.id)
        assert await manager.delete_hub_doc_as(admin.id, d2.id) == [("public_hub", "q.pdf")]
        with pytest.raises(HubDocNotFoundError):
            await manager.delete_hub_doc_as(admin.id, d2.id)

    async def test_delete_account_mentor(self, manager, mk_user):
        mentor = await mk_user("mentor")
        student = await mk_user("mentore", mentor_id=mentor.id)
        g = await manager.create_group(name="M", mentor_id=mentor.id,
                                       mentores_id=json.dumps([student.id]), n_member=1)
        await manager.delete_account(mentor.id, mentor.id)
        assert (await manager.list_user(id=student.id))[0].mentor_id is None     # mentoré sans mentor
        assert (await manager.list_groups(ids=[g.id]))[0].mentor_id is None      # groupe sans mentor
        assert await manager.list_user(id=mentor.id) == []                       # invisible
        gone = (await manager.list_user(id=mentor.id, include_deleted=True))[0]
        assert gone.is_deleted and gone.username == f"deleted_{mentor.id}"
        assert gone.password_hash is None and gone.email.endswith("@deleted.invalid")

    async def test_delete_account_student_leaves_everything(self, manager, mk_user):
        admin, student, peer = await mk_user("admin"), await mk_user("mentore"), await mk_user()
        g = await manager.create_group(name="E", mentores_id=json.dumps([student.id]), n_member=1)
        conv = await manager.create_conversation(sender_id=student.id, receiver_id=peer.id)
        await manager.send_conversation_message(conv.id, peer.id, "salut")
        await manager.update_user(student, profile_path="photo.png")
        files = await manager.delete_account(admin.id, student.id)              # supprimé par l'admin
        assert files == [("profile_img", "photo.png")]
        assert json.loads((await manager.list_groups(ids=[g.id]))[0].mentores_id) == []
        c = (await manager.list_conversation(ids=[conv.id]))[0]
        assert c.sender_left is True and c.receiver_left is False               # le pair garde l'historique
        with pytest.raises(ConversationClosedError):
            await manager.send_conversation_message(conv.id, peer.id, "tu es là ?")
        with pytest.raises(UserNotFoundError):                                  # un compte supprimé ne se connecte plus
            await manager._user_or_raise(student.id)
        # identifiants libérés : on peut recréer le même username
        again = await manager.create_user(
            "mentore", nom="a", prenom="b", username=student.username, email=student.email,
            telephone=student.telephone, filiere="GL")
        assert again.id != student.id

    async def test_delete_account_rules(self, manager, mk_user):
        admin, a, b = await mk_user("admin"), await mk_user(), await mk_user()
        with pytest.raises(AdminProtectedError):
            await manager.delete_account(admin.id, admin.id)
        with pytest.raises(AdminOnlyError):                                     # un autre simple utilisateur
            await manager.delete_account(a.id, b.id)
        with pytest.raises(UserNotFoundError):
            await manager.delete_account(admin.id, 987654)
        assert await manager.delete_account(a.id, a.id) == []                   # soi-même

    async def test_delete_account_moves_questionnaires_to_admin(self, manager, mk_user):
        admin, owner, student = await mk_user("admin"), await mk_user("mentor"), await mk_user("mentore")
        g = await manager.create_group(name="Qz", mentores_id=json.dumps([student.id]), n_member=1)
        q = await manager.create_question(owner.id, Q_CONTENT, group_id=g.id)
        await manager.submit_response(q.id, student.id, json.dumps({"answers": {"q1": 4}}))
        await manager.delete_account(owner.id, owner.id)
        assert (await manager.list_questions(ids=[q.id]))[0].owner_id == admin.id          # propriété transférée
        await manager.delete_account(student.id, student.id)
        assert await manager.count_responses(q.id) == 1                                     # la réponse anonyme reste
        assert await manager.has_responded(q.id, student.id) is False                      # marqueur effacé
