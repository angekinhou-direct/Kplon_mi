#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests des tâches périodiques (PeriodicTasks) : fichiers orphelins, comptes supprimés, cycle de vie."""

import os
import json
import time
import asyncio
import pytest

from kplonmi.managers.models import MessageSource, HubDocSource
from kplonmi.utils.periodic_tasks import PeriodicTasks

KINDS = ("conv_group_doc", "group_hub", "public_hub", "profile_img")


@pytest.fixture
def dirs(tmp_path):
    d = {k: str(tmp_path / k) for k in KINDS}
    for p in d.values():
        os.makedirs(p)
    return d


def touch(path, age_seconds=7200):
    open(path, "w").write("x")
    old = time.time() - age_seconds
    os.utime(path, (old, old))


def exists(dirs, kind, name):
    return os.path.exists(os.path.join(dirs[kind], name))


class TestOrphanFiles:

    async def test_only_orphans_are_removed(self, manager, mk_user, dirs):
        u = await mk_user("mentore")
        g = await manager.create_group(name="F", mentores_id=json.dumps([u.id]), n_member=1)
        conv_u = await mk_user()
        conv = await manager.create_conversation(sender_id=u.id, receiver_id=conv_u.id)
        await manager.create_message(content="", source=MessageSource.USER, conversation_id=conv.id,
                                     sender_id=u.id, is_file=True, path="ref_msg.pdf")
        await manager.create_hub_docs(path="ref_group.pdf", source=HubDocSource.GROUP, sender_id=u.id, group_id=g.id)
        await manager.create_hub_docs(path="ref_public.pdf", source=HubDocSource.PUBLIC, sender_id=u.id)
        await manager.update_user(u, profile_path="ref_photo.png")

        for kind, name in (("conv_group_doc", "ref_msg.pdf"), ("group_hub", "ref_group.pdf"),
                           ("public_hub", "ref_public.pdf"), ("profile_img", "ref_photo.png")):
            touch(os.path.join(dirs[kind], name))                          # référencés : à garder
        for kind in KINDS:
            touch(os.path.join(dirs[kind], "orphelin.bin"))                # vieux orphelins : à supprimer
            touch(os.path.join(dirs[kind], "upload_en_cours.bin"), age_seconds=5)   # récent : à garder (délai de grâce)
        touch(os.path.join(dirs["profile_img"], "default.jpeg"))           # fichier par défaut : à garder

        tasks = PeriodicTasks(manager, dirs=dirs, file_grace=3600, default_profile="default.jpeg")
        result = await tasks.run_once("purge_orphan_files")
        assert all(result[k] == 1 for k in KINDS)

        for kind in KINDS:
            assert not exists(dirs, kind, "orphelin.bin")
            assert exists(dirs, kind, "upload_en_cours.bin")
        assert exists(dirs, "conv_group_doc", "ref_msg.pdf") and exists(dirs, "group_hub", "ref_group.pdf")
        assert exists(dirs, "public_hub", "ref_public.pdf") and exists(dirs, "profile_img", "ref_photo.png")
        assert exists(dirs, "profile_img", "default.jpeg")
        assert tasks.last["purge_orphan_files"]["result"] == result

    async def test_nothing_deleted_if_db_query_fails(self, manager, dirs):
        touch(os.path.join(dirs["public_hub"], "orphelin.bin"))

        class BrokenDB:
            async def list_referenced_files(self):
                raise RuntimeError("base indisponible")

        tasks = PeriodicTasks(BrokenDB(), dirs=dirs, file_grace=0)
        with pytest.raises(RuntimeError):
            await tasks.run_once("purge_orphan_files")
        assert exists(dirs, "public_hub", "orphelin.bin")                  # dans le doute, on ne supprime rien


class TestPurgeDeletedUsers:

    async def test_only_unreferenced_deleted_accounts_are_purged(self, manager, mk_user, dirs):
        admin = await mk_user("admin")
        lonely, talkative = await mk_user("mentore"), await mk_user("mentore")
        g = await manager.create_group(name="P", mentores_id=json.dumps([talkative.id]), n_member=1)
        await manager.send_group_message(g.id, talkative.id, "j'étais là")
        await manager.delete_account(lonely.id, lonely.id)
        await manager.delete_account(talkative.id, talkative.id)

        tasks = PeriodicTasks(manager, dirs=dirs)
        assert await tasks.run_once("purge_deleted_users") >= 1
        assert await manager.list_user(id=lonely.id, include_deleted=True) == []            # vraiment supprimé
        kept = await manager.list_user(id=talkative.id, include_deleted=True)               # a écrit dans un groupe : gardé
        assert kept and kept[0].is_deleted
        msgs = await manager.list_messages(group_ids=[g.id])
        assert [m.sender_id for m in msgs] == [talkative.id]                                # l'historique reste cohérent
        # le groupe supprimé par l'admin libère le compte au passage suivant
        await manager.delete_group_as(admin.id, g.id)
        await tasks.run_once("purge_deleted_users")
        assert await manager.list_user(id=talkative.id, include_deleted=True) == []

    async def test_admin_never_purged(self, manager, mk_user, dirs):
        admin = await mk_user("admin")
        await PeriodicTasks(manager, dirs=dirs).run_once("purge_deleted_users")
        assert await manager.list_user(id=admin.id)


class TestLifecycle:

    async def test_start_runs_tasks_and_stop_is_clean(self, manager, dirs):
        tasks = PeriodicTasks(manager, dirs=dirs, initial_delay=0,
                              intervals={"purge_orphan_files": 0.05, "purge_deleted_users": 0.05, "optimize_db": 0.05})
        await tasks.start()
        await tasks.start()                                  # idempotent
        await asyncio.sleep(0.3)
        await tasks.stop()
        await tasks.stop()                                   # idempotent
        assert set(tasks.last) == {"purge_orphan_files", "purge_deleted_users", "optimize_db"}
        assert all("error" not in v for v in tasks.last.values())
        assert tasks._running == []

    async def test_failing_task_does_not_stop_others(self, manager, dirs):
        tasks = PeriodicTasks(manager, dirs=dirs, initial_delay=0,
                              intervals={"purge_orphan_files": 99, "purge_deleted_users": 99, "optimize_db": 99})

        async def boom():
            raise ValueError("raté")
        calls = []

        async def ok():
            calls.append(1)
        tasks.register("boom", boom, 0.05)
        tasks.register("ok", ok, 0.05)
        await tasks.start()
        await asyncio.sleep(0.3)
        await tasks.stop()
        assert "ValueError" in tasks.last["boom"]["error"]
        assert len(calls) >= 2                               # « ok » a continué de tourner malgré « boom »
