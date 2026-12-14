#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enregistrement des fichiers envoyés.

- Le nom d'origine est conservé à la fin du nom stocké (`dossier--uuid__nom.pdf`).
- `max_bytes` : la taille est comptée PENDANT la copie ; au-delà, la copie s'arrête et le fichier
  partiel est supprimé (on ne se fie jamais à un en-tête envoyé par le client).
- Les extensions que le navigateur exécuterait (.svg, .html, ...) sont refusées.
"""

import os
import re
import aiofiles
from fastapi import UploadFile
from uuid import uuid4

from kplonmi.configs.config import BLOCKED_UPLOAD_EXTENSIONS

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")
_CHUNK = 64 * 1024


class UploadRejected(Exception):
    """Fichier refusé (trop gros ou type interdit)."""
    status_code = 400


class FileTooLarge(UploadRejected):
    status_code = 413


class FileTypeNotAllowed(UploadRejected):
    status_code = 415


def clean_original_name(filename: str | None, max_len: int = 80) -> str:
    """Nom d'origine réduit à des caractères sûrs (jamais de séparateur de dossier)."""
    base = os.path.basename((filename or "").replace("\\", "/"))
    base = _SAFE.sub("_", base).strip("._")
    return base[-max_len:] if base else ""


async def save_file(file: UploadFile, outdir: str, max_bytes: int | None = None):
    if not outdir or not isinstance(outdir, str):
        return None, None

    original = clean_original_name(getattr(file, "filename", None))
    ext = os.path.splitext(original)[1].lower()
    if ext in BLOCKED_UPLOAD_EXTENSIONS:
        raise FileTypeNotAllowed(f"Type de fichier interdit ({ext}).")

    os.makedirs(outdir, exist_ok=True)
    name = f"{os.path.basename(outdir)}--{str(uuid4())}"
    if original:
        name = f"{name}__{original}"
    filename = os.path.join(outdir, name)
    total = 0
    try:
        async with aiofiles.open(filename, "wb") as f:
            while chunk := await file.read(_CHUNK):
                total += len(chunk)
                if max_bytes is not None and total > max_bytes:
                    raise FileTooLarge(f"Fichier trop lourd (max {max_bytes // (1024 * 1024)} Mo).")
                await f.write(chunk)
    except BaseException:
        try:
            os.unlink(filename)          # jamais de fichier partiel
        except OSError:
            pass
        raise

    return filename, name
