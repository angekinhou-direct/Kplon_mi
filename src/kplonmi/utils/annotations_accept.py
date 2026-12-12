#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Oct 27 21:08:14 2026

@author: hounsousamuel
"""

import types
from typing import Union, get_args, get_origin

def _annotation_accepts(annotation, value) -> bool:
    origin = get_origin(annotation)

    # 1. Union (typing.Union ou PEP 604)
    if origin is Union or origin is types.UnionType:
        return any(_annotation_accepts(arg, value) for arg in get_args(annotation))

    # 2. Autres génériques (List, Dict, ...) : on peut soit tester l'origin,
    #    soit déléguer à Pydantic. Ici on teste l'origin.
    if origin is not None:
        return isinstance(value, origin)

    # 3. Type simple
    if annotation is type(None):
        return value is None
    return isinstance(value, annotation)