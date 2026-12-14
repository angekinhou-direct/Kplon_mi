#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Oct 27 09:11:10 2026

@author: hounsousamuel
"""

import os
from dotenv import load_dotenv
load_dotenv()   # lit .env (sans écraser l'environnement) : origines autorisées, docs...

BASEDIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.abspath(
    os.path.join(
        BASEDIR, "..", "database"
    )
)
os.makedirs(DB_DIR, exist_ok=True)
DB_NAME = "kplonmi.db"
DB_FILE = os.path.join(DB_DIR, DB_NAME)

UPLOAD_DIR = os.path.abspath(os.path.join(BASEDIR, "..", "upload_files"))
os.makedirs(UPLOAD_DIR, exist_ok=True)

PROFILE_DIR = os.path.join(UPLOAD_DIR, "profiles")
os.makedirs(PROFILE_DIR, exist_ok=True)

CONV_GROUP_DIR = os.path.join(UPLOAD_DIR, "conv_group_docs")
os.makedirs(CONV_GROUP_DIR, exist_ok=True)

GROUP_HUB_DIR = os.path.join(UPLOAD_DIR, "group_hub")
os.makedirs(GROUP_HUB_DIR, exist_ok=True)

PUBLIC_DIR = os.path.join(UPLOAD_DIR, "public_hub")
os.makedirs(PUBLIC_DIR, exist_ok=True)

DEFAULT_PROFILE = "default.jpeg"
# Origines autorisées (CORS + WebSocket). Dev : "*". Production : KPLONMI_ALLOWED_ORIGINS=https://mon-site.com,https://autre.com
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("KPLONMI_ALLOWED_ORIGINS", "*").split(",") if o.strip()] or ["*"]
# /api/docs, /api/redoc, /api/openapi : KPLONMI_ENABLE_DOCS=0 pour les cacher en production
ENABLE_DOCS = os.getenv("KPLONMI_ENABLE_DOCS", "1") != "0"

LIMITE = 50
TOKEN_LIFETIME = 3600               # secondes (1 h)
TOKEN_MAX_SESSION = 12 * 3600
TOKEN_REFRESH_GRACE = 7 * 24 * 3600  # un token expiré depuis moins de 7 jours peut être rafraîchi
NBF = 1
DEFAULT_REFRESH_GRACE_SECONDS = 300
DEFAULT_MAX_SESSION_SECONDS = 12 * 3600


API_HOST = "127.0.0.1"
API_PORT = 8080

MAX_GROUP = 7
MAX_ANSWER_TEXT_LEN = 4000
MAX_GROUPS_PER_MENTOR = 1
MIN_RESPONSES_FOR_RESULTS = 3

# --- Tâches périodiques (secondes) ---
PERIODIC_INTERVALS = {
    "purge_orphan_files": 6 * 3600,     # fichiers du disque que plus aucune ligne ne référence
    "purge_deleted_users": 12 * 3600,   # comptes anonymisés plus référencés
    "optimize_db": 24 * 3600,           # WAL checkpoint + PRAGMA optimize
}
PERIODIC_INITIAL_DELAY = 60             # attente après le démarrage avant le 1er passage
ORPHAN_FILE_GRACE = 3600                # un fichier plus récent que ça n'est jamais supprimé (upload en cours)

# --- Sécurité ---
SIGNUP_LIMIT = "5/minute"        # inscriptions par IP : chaque inscription peut créer un groupe
WS_TICKET_TTL = 30               # durée de vie (s) d'un ticket de connexion WebSocket, à usage unique
GROUP_NAME_MAX = 60

# --- Suivi d'activité (dashboard, cahier des charges P1/P2) ---
INACTIVITY_DAYS = 7              # sans message depuis ce nombre de jours : membre signalé « inactif »
MIN_GROUP_SIZE = 5               # cahier : groupes de 5 à 7 bacheliers
PASSWORD_MIN_LEN = 8
PROFILE_MAX_BYTES = 5 * 1024 * 1024   # photo de profil : 5 Mo max

# --- Fichiers envoyés ---
UPLOAD_MAX_BYTES = 20 * 1024 * 1024      # fichier de discussion / de hub : 20 Mo max
UPLOAD_MAX_FILES = 5                     # fichiers par requête
PUBLIC_UPLOAD_LIMIT = "10/minute"        # route publique (photo d'inscription) : plus stricte que LIMITE
# Extensions refusées à l'envoi : un navigateur pourrait les EXÉCUTER (script dans un SVG / HTML...)
BLOCKED_UPLOAD_EXTENSIONS = {
    ".svg", ".svgz", ".html", ".htm", ".xhtml", ".shtml", ".xml", ".xsl", ".js", ".mjs", ".hta", ".swf",
}

# --- Messages WebSocket : débit maximum par connexion ---
WS_RATE_MAX = 10                         # messages ...
WS_RATE_WINDOW = 10                      # ... par fenêtre de N secondes
