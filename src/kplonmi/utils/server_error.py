#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Wed Oct 28 07:22:44 2026

@author: hounsousamuel
"""

from fastapi import HTTPException, status

def _server_error(e: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"error": str(e), "type": type(e).__name__},
    )
