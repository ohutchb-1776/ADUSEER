"""Thin psycopg helpers."""

from __future__ import annotations

import psycopg

from .config import db_url


def connect(url: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(url or db_url(), autocommit=autocommit)


def db_available(url: str | None = None) -> bool:
    try:
        with psycopg.connect(url or db_url(), connect_timeout=3) as conn:
            conn.execute("SELECT postgis_version()")
        return True
    except Exception:
        return False
