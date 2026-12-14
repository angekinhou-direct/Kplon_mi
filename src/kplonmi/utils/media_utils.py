#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Type MIME d'une image d'après ses premiers octets (jamais d'après le nom ni l'en-tête du client)."""


def sniff_image(path: str) -> str:
    """image/jpeg|png|gif|webp si les octets le confirment, sinon application/octet-stream."""
    try:
        with open(path, "rb") as f:
            head = f.read(12)
    except OSError:
        return "application/octet-stream"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG"):
        return "image/png"
    if head[:4] == b"GIF8":
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"
