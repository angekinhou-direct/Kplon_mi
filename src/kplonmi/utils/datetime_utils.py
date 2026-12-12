#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Oct 27 09:38:35 2026

@author: hounsousamuel
"""

from datetime import datetime, timezone

def utcnow():
    """Retourne la date/heure UTC actuelle avec fuseau horaire.

    Returns:
        datetime: Date/heure actuelle en UTC.
    """
    dt = datetime.now(tz=timezone.utc)
    dt.replace(tzinfo=None)
    return dt