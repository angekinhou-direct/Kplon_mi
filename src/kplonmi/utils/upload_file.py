#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enregistrement des fichiers envoyés.

AJOUT : le nom d'origine est conservé à la fin du nom stocké (`dossier--uuid__nom.pdf`).
Avant, tout devenait `dossier--uuid` : impossible d'afficher un nom lisible dans un hub.
"""

import os
import re
import aiofiles
from fastapi import UploadFile
from uuid import uuid4

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def clean_original_name(filename: str | None, max_len: int = 80) -> str:
    """Nom d'origine réduit à des caractères sûrs (jamais de séparateur de dossier)."""
    base = os.path.basename((filename or "").replace("\\", "/"))
    base = _SAFE.sub("_", base).strip("._")
    return base[-max_len:] if base else ""


async def save_file(file: UploadFile, outdir: str):
    if not outdir or not isinstance(outdir, str):
        return None, None

    os.makedirs(outdir, exist_ok=True)
    name = f"{os.path.basename(outdir)}--{str(uuid4())}"
    original = clean_original_name(getattr(file, "filename", None))
    if original:
        name = f"{name}__{original}"
    filename = os.path.join(outdir, name)
    async with aiofiles.open(filename, "wb") as f:
        while chunck := await file.read(1024):
            await f.write(chunck)

    return filename, name
