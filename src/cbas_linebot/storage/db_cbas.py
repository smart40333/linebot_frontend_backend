"""Connection helpers for the legacy CBAS database (read-only + Quota_Asking upserts)."""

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
    conn = pyodbc.connect(**settings.cbas_db_conn_kwargs)
    try:
        yield conn
    finally:
        conn.close()


async def run_blocking(fn: Callable[..., T], *args, **kwargs) -> T:
    return await asyncio.to_thread(fn, *args, **kwargs)
