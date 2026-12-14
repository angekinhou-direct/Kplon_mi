#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 09:13:17 2026

@author: hounsousamuel
"""

import os
from contextlib import asynccontextmanager
from slowapi.errors import RateLimitExceeded
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import JSONResponse, FileResponse

from kplonmi.api.state import get_db_manager
from kplonmi.utils.limiter import limiter, get_remote_address
from kplonmi.configs.config import ALLOWED_ORIGINS, LIMITE, ENABLE_DOCS
from kplonmi.configs.frontend_config import (
    REACT_EXISTS, BUILD_DIR, BUILD_URL, STATIC_URL,
    STATIC_DIR, INDEX_FILE
)
from kplonmi.utils.safe_path import safe_file
from kplonmi.api.state import get_auth_depends
from kplonmi.api.router import router as main_router
from kplonmi.api.extra_router import router as extra_router
from kplonmi.api.auth_router import router as auth_router
from kplonmi.api.ws_router import router as ws_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    db_m = await get_db_manager()
    # Communautés mentors / mentorés : toujours présentes
    await db_m.ensure_default_communities()
    from kplonmi.utils.periodic_tasks import PeriodicTasks
    periodic = PeriodicTasks(db_m)
    await periodic.start()
    app.state.periodic_tasks = periodic
    print("API Kplonmi lancée !!!")
    yield
    await periodic.stop()
    print("API fermée !!!")


app = FastAPI(
    title="Kplonmi",
    version="2.0.0",
    description="",
    docs_url='/api/docs' if ENABLE_DOCS else None,
    redoc_url="/api/redoc" if ENABLE_DOCS else None,
    openapi_url="/api/openapi.json" if ENABLE_DOCS else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.state.limiter = limiter


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """En-têtes de sécurité sur toutes les réponses HTTP (ceux déjà posés par une route sont conservés)."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


if REACT_EXISTS:
    app.mount(BUILD_URL, StaticFiles(directory=BUILD_DIR), name="build")
    app.mount(STATIC_URL, StaticFiles(directory=STATIC_DIR), name="static")
    

# =============================================================================
# INTÉGRATION DES ROUTEURS
# =============================================================================

_ROUTERS = [
    (main_router, "core", True),
    (extra_router, "core", True),      # routes ajoutées pour le frontend (profil, recherche, dashboard...)
    (ws_router, "ws", False),
    (auth_router, "auth", False),
]

dependencies = [
    Depends(get_auth_depends().verify_token)
]

for router, name, dependencie in _ROUTERS:
    app.include_router(
        router=router,
        prefix=f"/api/{name}",
        **({"dependencies": dependencies} if dependencie else {})
    )
    
    
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={
            "error": "Trop rapide!",
            "message": f"{LIMITE} requêtes max par minute",
            "retry_after": 60
        }
    )


# =============================================================================
# AUTRES ROUTES
# =============================================================================

@app.get("/api/rate-limit-status")
@limiter.limit(f"{LIMITE}/minute")
async def rate_limit_status(request: Request):
    return {
        "ip": get_remote_address(request),
        "limit": f"{LIMITE}/minute"
    }


if ENABLE_DOCS:
    @app.get(path="/api/openapi")
    async def _open_api():
        return app.openapi()


@app.get("/")
async def home():
    if REACT_EXISTS:
        return FileResponse(INDEX_FILE, headers={"Cache-Control": "no-cache"})
    return {
        "message": "En construction"
    }
    

@app.get("/{full_path:path}")
async def catch_all(full_path: str):
    """Fichiers du build React (config.json, favicon...) puis, pour React Router, index.html.

    CORRIGÉ : la branche `build/` faisait os.path.join(BUILD_DIR, chemin) sans contrôle
    (« build/../../.env » sort du dossier), et les fichiers à la racine du build (config.json,
    favicon) étaient remplacés par index.html. Tout passe maintenant par safe_file().
    """
    excluded_prefixes = ["api/", "docs", "redoc", "openapi.json"]
    if any(full_path.startswith(prefix) for prefix in excluded_prefixes):
        raise HTTPException(404, detail="Route non trouvée")

    if ".." in full_path.split("/") or "\x00" in full_path or os.path.isabs(full_path):
        raise HTTPException(status_code=404, detail="Introuvable")

    if not REACT_EXISTS:
        raise HTTPException(404, detail="Route non trouvée")

    if full_path:
        file_path = safe_file(BUILD_DIR, full_path)
        if file_path is not None:
            return FileResponse(file_path)
        if os.path.splitext(full_path)[1]:       # un fichier (.js, .json, .png) absent : vrai 404
            raise HTTPException(status_code=404, detail="Introuvable")
    return FileResponse(INDEX_FILE, headers={"Cache-Control": "no-cache"})


def _routes():
    """
    Affiche toutes les routes enregistrées dans l'application.

    Utile pour le débogage.
    """
    for route in app.routes:
        print("Nom :", type(route).__name__)
        print("Name :", route.name)
        print("Path :", route.path)
        try:
            print("Methode :", route.methods)
        except Exception: 
            print("Methode : N/A")
        print()

if __name__ == "__main__":
    import nest_asyncio
    nest_asyncio.apply()
    _routes()
    