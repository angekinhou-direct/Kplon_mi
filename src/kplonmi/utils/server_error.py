#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Erreur 500 : le détail reste dans les logs du serveur, le client ne reçoit qu'un identifiant."""

import logging
from uuid import uuid4
from fastapi import HTTPException, status

logger = logging.getLogger("kplonmi_logger")


def _server_error(e: Exception) -> HTTPException:
    error_id = uuid4().hex[:8]
    logger.error("Erreur interne [%s] %s: %s", error_id, type(e).__name__, e, exc_info=e)
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"message": f"Erreur interne du serveur (réf. {error_id}).", "error_id": error_id},
    )
