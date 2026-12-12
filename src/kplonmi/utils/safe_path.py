#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 09:24:06 2026

@author: hounsousamuel
"""

from pathlib import Path


def safe_file(base_dir: str | Path, relative_path: str) -> Path | None:
    """
    Retourne le chemin du fichier demandé s'il est sûr, sinon None.

    None est retourné si :
      - le chemin final sort de `base_dir` (".." au milieu, chemin absolu, lien symbolique sortant),
      - le chemin n'existe pas ou n'est pas un fichier (dossier, par exemple),
      - le chemin est invalide (octet nul...).

    Exemples (base_dir = /srv/build) :
        safe_file("/srv/build", "static/app.js")           -> /srv/build/static/app.js   (s'il existe)
        safe_file("/srv/build", "static/../../etc/passwd") -> None
        safe_file("/srv/build", "/etc/passwd")             -> None
        safe_file("/srv/build", "static/absent.js")        -> None
    """
    try:
        base = Path(base_dir).resolve()
        target = (base / relative_path).resolve()
    except (OSError, ValueError):
        return None
    if base in target.parents and target.is_file():
        return target
    return None
