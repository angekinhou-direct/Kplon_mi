#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Nov  1 09:37:42 2026

@author: hounsousamuel
"""


import os
BASEDIR = os.path.abspath(os.path.dirname(__file__))
NOT_BEFORE = 0.1
EXP = 60 * 5
FRONTEND_DIST_FOLDER = "KPLONMI_FRONTEND"
BUILD_FOLDER = "dist"

BUILD_DIR = os.path.abspath(os.path.join(BASEDIR, "..", FRONTEND_DIST_FOLDER, BUILD_FOLDER))
STATIC_DIR = os.path.abspath(os.path.join(BUILD_DIR, "assets"))
INDEX_FILE = os.path.join(BUILD_DIR, "index.html")

REACT_EXISTS = all(
    os.path.exists(path)
    for path in [
        BUILD_DIR, STATIC_DIR, INDEX_FILE
    ]
)
STATIC_URL = "/assets"
BUILD_URL = "/dist"