"""Run a .sql migration file by splitting on GO and executing each batch.

The first batch (CREATE DATABASE) connects to master; subsequent batches connect to CBAS_LineBot.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pyodbc

from cbas_linebot.core.config import settings


def connect(database: str) -> pyodbc.Connection:
    kwargs = settings.linebot_db_conn_kwargs if database == settings.linebot_db_name else {
        **settings.linebot_db_conn_kwargs,
        "database": database,
    }
    conn = pyodbc.connect(
        **kwargs,
        autocommit=True,
    )
    return conn


def split_batches(sql: str) -> list[str]:
    parts = re.split(r"^\s*GO\s*$", sql, flags=re.MULTILINE | re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def main(path: Path) -> int:
    sql = path.read_text(encoding="utf-8")
    batches = split_batches(sql)
    print(f"Loaded {len(batches)} batches from {path.name}")

    current_db = "master"
    conn = connect(current_db)
    cur = conn.cursor()

    for i, batch in enumerate(batches, start=1):
        head = batch.splitlines()[0][:80]
        print(f"[{i}/{len(batches)}] {head}")

        if re.search(r"^\s*USE\s+(\w+)", batch, re.IGNORECASE | re.MULTILINE):
            target = re.search(r"^\s*USE\s+(\w+)", batch, re.IGNORECASE | re.MULTILINE).group(1)
            cur.close()
            conn.close()
            current_db = target
            conn = connect(current_db)
            cur = conn.cursor()
            stripped = re.sub(r"^\s*USE\s+\w+\s*;?\s*$", "", batch, flags=re.IGNORECASE | re.MULTILINE).strip()
            if not stripped:
                continue
            batch = stripped

        try:
            cur.execute(batch)
            while cur.nextset():
                pass
        except pyodbc.Error as exc:
            print(f"  ERROR: {exc}")
            return 1

    cur.close()
    conn.close()
    print("OK")
    return 0


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("db/migrations/001_init_cbas_linebot.sql")
    sys.exit(main(p))
