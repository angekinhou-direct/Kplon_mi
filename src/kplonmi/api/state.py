#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 07:45:20 2026

@author: hounsousamuel
"""

import sys
import uvicorn
import threading
from kplonmi.configs.config import DB_FILE
from kplonmi.managers.db_manager import DBManager
from kplonmi.api.ws_manager import WSManager
from kplonmi.utils.auth_depends import AuthDepends
from kplonmi.api._state import ADMIN_JWT_KEYS

_db_manager: DBManager | None = None
_ws_manager: WSManager | None = None
_auth_depends: AuthDepends | None = None
server = None

async def get_db_manager() -> DBManager:
    global _db_manager
    if not _db_manager:
        _db_manager = DBManager(f"sqlite+aiosqlite:///{DB_FILE}")
    return _db_manager


def get_ws_manager() -> WSManager:
    """Gestionnaire WebSocket unique (en mémoire : valable avec workers=1, comme dans start())."""
    global _ws_manager
    if _ws_manager is None:
        _ws_manager = WSManager()
    return _ws_manager

def get_auth_depends() -> AuthDepends:
    global _auth_depends
    if not _auth_depends:
        _auth_depends = AuthDepends(algorithm=None, key=ADMIN_JWT_KEYS)
    return _auth_depends

def get_loop():
    return "uvloop" if sys.platform != "win32" else "asyncio"

def start(app, host: str = "0.0.0.0", port: int = 8000):
    """
    Démarre le serveur dans un thread séparé.

    Args:
        app (FastAPI): L'application FastAPI.
        host (str, optional): L'hôte d'écoute. Par défaut "0.0.0.0".
        port (int, optional): Le port d'écoute. Par défaut 8000.

    Returns:
        tuple: (thread, server) - Le thread et l'instance du serveur.
    """
    global server
    config = uvicorn.Config(
        app=app, 
        host=host, 
        port=port, 
        loop=get_loop(), 
        use_colors=True, 
        workers=1,
        ws_max_size=65536,   # plafond d'un message WebSocket (64 Ko) : remplace toute limite en base
    )
    server = uvicorn.Server(config=config)
    th = threading.Thread(target=server.run, daemon=True)
    return th, server


def stop(th: threading.Thread, timeout: int = 5):
    """
    Arrête proprement le thread serveur.

    Args:
        th (threading.Thread): Le thread du serveur.
        timeout (int, optional): Timeout d'attente. Par défaut 5.
    """
    print("Arrêt du serveur...")
    th.join(timeout)
    print("Serveur arrêté.")
