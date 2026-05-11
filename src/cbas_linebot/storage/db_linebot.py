"""Connection helpers for the CBAS_LineBot database (bot-owned)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import contextmanager
from typing import TypeVar

import pyodbc

from cbas_linebot.core.config import settings

T = TypeVar("T")


@contextmanager
def connect():
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    try:
        yield conn
    finally:
        conn.close()


def rows_as_dicts(cursor) -> list[dict]:
    if cursor.description is None:
        return []
    cols = [c[0] for c in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def row_as_dict(cursor) -> dict | None:
    if cursor.description is None:
        return None
    cols = [c[0] for c in cursor.description]
    row = cursor.fetchone()
    return dict(zip(cols, row)) if row else None


async def run_blocking(fn: Callable[..., T], *args, **kwargs) -> T:
    return await asyncio.to_thread(fn, *args, **kwargs)
