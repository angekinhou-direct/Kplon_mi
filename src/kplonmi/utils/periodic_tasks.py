#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tâches périodiques de maintenance, lancées et arrêtées dans le lifespan de l'API.

    periodic = PeriodicTasks(db_manager)
    await periodic.start()      # au démarrage
    await periodic.stop()       # à l'arrêt

Chaque tâche tourne dans sa propre boucle : une erreur est enregistrée (`last`) et loggée,
elle n'arrête ni la tâche suivante ni les autres. Pour ajouter une tâche : `register(nom, coroutine, intervalle)`.
"""

import os
import time
import asyncio
from typing import Awaitable, Callable
from kplonmi.configs.config import (
    PERIODIC_INTERVALS, PERIODIC_INITIAL_DELAY, ORPHAN_FILE_GRACE, DEFAULT_PROFILE,
    CONV_GROUP_DIR, GROUP_HUB_DIR, PUBLIC_DIR, PROFILE_DIR,
)
from kplonmi.utils.datetime_utils import utcnow


class PeriodicTasks:
    def __init__(
        self,
        db_manager,
        intervals: dict[str, float] | None = None,
        initial_delay: float = PERIODIC_INITIAL_DELAY,
        file_grace: float = ORPHAN_FILE_GRACE,
        dirs: dict[str, str] | None = None,
        default_profile: str = DEFAULT_PROFILE,
    ):
        self.db = db_manager
        self.initial_delay = initial_delay
        self.file_grace = file_grace
        self.default_profile = default_profile
        self.dirs = dirs or {
            "conv_group_doc": CONV_GROUP_DIR, "group_hub": GROUP_HUB_DIR,
            "public_hub": PUBLIC_DIR, "profile_img": PROFILE_DIR,
        }
        self._registry: dict[str, tuple[Callable[[], Awaitable], float]] = {}
        self._running: list[asyncio.Task] = []
        self.last: dict[str, dict] = {}          # dernier résultat (ou erreur) de chaque tâche

        intervals = {**PERIODIC_INTERVALS, **(intervals or {})}
        self.register("purge_orphan_files", self.purge_orphan_files, intervals["purge_orphan_files"])
        self.register("purge_deleted_users", self.purge_deleted_users, intervals["purge_deleted_users"])
        self.register("optimize_db", self.optimize_db, intervals["optimize_db"])

    # -- registre / cycle de vie ---------------------------------------------------
    def register(self, name: str, fn: Callable[[], Awaitable], interval: float) -> None:
        self._registry[name] = (fn, interval)

    async def start(self) -> None:
        if self._running:
            return
        self._running = [
            asyncio.create_task(self._loop(name, fn, interval), name=f"periodic:{name}")
            for name, (fn, interval) in self._registry.items()
        ]

    async def stop(self) -> None:
        tasks, self._running = self._running, []
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def run_once(self, name: str):
        """Exécute une tâche tout de suite (tests, ou route d'administration)."""
        fn, _ = self._registry[name]
        result = await fn()
        self.last[name] = {"at": utcnow().isoformat(), "result": result}
        return result

    async def _loop(self, name: str, fn, interval: float) -> None:
        await asyncio.sleep(self.initial_delay)
        while True:
            try:
                self.last[name] = {"at": utcnow().isoformat(), "result": await fn()}
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.last[name] = {"at": utcnow().isoformat(), "error": f"{type(e).__name__}: {e}"}
                print(f"   ⚠️  tâche périodique « {name} » en échec: {type(e).__name__}: {e}")
            await asyncio.sleep(interval)

    # -- tâches ------------------------------------------------------------------------
    async def purge_orphan_files(self) -> dict:
        """Supprime les fichiers du disque que plus aucune ligne de la base ne référence.

        Gardes-fous : on ne touche jamais au fichier de profil par défaut, ni aux fichiers plus
        récents que `file_grace` (un upload écrit le fichier AVANT la ligne en base).
        """
        referenced = await self.db.list_referenced_files()    # si cet appel échoue, on ne supprime rien
        return await asyncio.to_thread(self._purge_sync, referenced)

    def _purge_sync(self, referenced: dict[str, set[str]]) -> dict:
        removed: dict[str, int] = {}
        now = time.time()
        for kind, directory in self.dirs.items():
            keep = referenced.get(kind, set())
            count = 0
            if not os.path.isdir(directory):
                continue
            for entry in os.scandir(directory):
                if not entry.is_file() or entry.name in keep:
                    continue
                if kind == "profile_img" and entry.name == self.default_profile:
                    continue
                if now - entry.stat().st_mtime < self.file_grace:
                    continue
                try:
                    os.remove(entry.path)
                    count += 1
                except OSError as e:
                    print(f"   ⚠️  fichier orphelin non supprimé ({entry.path}): {e}")
            removed[kind] = count
        return removed

    async def purge_deleted_users(self) -> int:
        return await self.db.purge_deleted_users()

    async def optimize_db(self) -> None:
        await self.db.optimize()
