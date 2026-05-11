"""AS/400 (IBM i, DB2 for i) connection helpers — DSN-based.

DSN, user, password are read from settings (i.e. `.env`). No credentials
are hardcoded in this file (audit fix #5, 2026-05-06 follow-up).

Library / schema: FSPFLIB
Customer master:  FSPFLIB.FSPCS0M  (CBASCODE='Y' filters CBAS customers)
"""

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
    conn = pyodbc.connect(
        f"DSN={settings.as400_dsn}",
        UID=settings.as400_user,
        PWD=settings.as400_password,
    )
    try:
        yield conn
    finally:
        conn.close()


def fetch_cbas_customers() -> list[tuple[str, str, str, str]]:
    """Return [(cusid, cusname, email, cellphone), ...] for all CBAS customers."""
    sql = (
        "SELECT CUSID, CUSNAME, EMAIL, CELLPHONE "
        "FROM FSPFLIB.FSPCS0M WHERE CBASCODE = 'Y'"
    )
    out: list[tuple[str, str, str, str]] = []
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        for r in cur.fetchall():
            cusid    = (r[0] or "").strip()
            cusname  = (r[1] or "").strip()
            email    = (r[2] or "").strip()
            cellphone = (r[3] or "").strip()
            if cusid:
                out.append((cusid, cusname, email, cellphone))
    return out


async def run_blocking(fn: Callable[..., T], *args, **kwargs) -> T:
    return await asyncio.to_thread(fn, *args, **kwargs)
