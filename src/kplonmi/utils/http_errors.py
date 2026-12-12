#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traduit une DBError en HTTPException (statut + message + code)."""

from fastapi import HTTPException
from kplonmi.managers.db_errors import (
    DBError, NotFoundError, AccessDeniedError, StateConflictError,
    DuplicateObject, AdminAlreadyExists, DBValidationError,
    InvalidArgumentTypeError, PersistenceError,
)

import logging
logger = logging.getLogger("kplonmi_logger")

def db_error_status(e: DBError) -> int:
    if isinstance(e, NotFoundError):
        return 404
    if isinstance(e, AccessDeniedError):
        return 403
    if isinstance(e, (StateConflictError, DuplicateObject, AdminAlreadyExists)):
        return 409
    if isinstance(e, (DBValidationError, InvalidArgumentTypeError)):
        return 422
    if isinstance(e, PersistenceError):
        return 500
    return 400


def db_error_to_http(e: DBError) -> HTTPException:
    status = db_error_status(e)
    # Détails complets côté serveur uniquement
    logger.warning("DBError %s: %s | context=%s", e.code, e, e.context)
    return HTTPException(
        status_code=status,
        detail={"message": e.user_message, "code": e.code},
    )
