"""Sync derived CB master tables from legacy CBAS into CBAS_LineBot.

CB_Info on CBAS_LineBot is the runtime lookup source for order/security
resolution and quota guarantee context.  The upstream CBAS.dbo.CB_Info table is
updated outside this repo, so this module copies it into CBAS_LineBot on a
schedule.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from cbas_linebot.storage import db_linebot


@dataclass
class TableSyncResult:
    table: str
    source_rows: int
    target_rows_before: int
    target_rows_after: int
    inserted: int
    backup_table: str | None = None
    max_update_date: str | None = None


def _q(name: str) -> str:
    return "[" + name.replace("]", "]]" ) + "]"


def _count(cur, db: str, table: str) -> int:
    cur.execute(f"SELECT COUNT(*) FROM {_q(db)}.dbo.{_q(table)}")
    return int(cur.fetchone()[0] or 0)


def _columns(cur, db: str, table: str) -> list[dict]:
    cur.execute(
        f"""
        SELECT c.name, c.is_identity, c.is_computed, c.column_id
        FROM {_q(db)}.sys.columns c
        WHERE c.object_id = OBJECT_ID(?)
        ORDER BY c.column_id
        """,
        f"{db}.dbo.{table}",
    )
    return [
        {"name": r[0], "identity": bool(r[1]), "computed": bool(r[2]), "column_id": int(r[3])}
        for r in cur.fetchall()
    ]


def sync_cb_info_from_cbas(*, create_backup: bool = False) -> TableSyncResult:
    """Replace CBAS_LineBot.dbo.CB_Info with CBAS.dbo.CB_Info.

    The target keeps its computed `CodeKey` column; only real columns shared by
    source and target are inserted.  Run inside one transaction.
    """
    src_db = "CBAS"
    dst_db = "CBAS_LineBot"
    table = "CB_Info"
    backup_table: str | None = None
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        source_rows = _count(cur, src_db, table)
        target_before = _count(cur, dst_db, table)
        if create_backup:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"Backup_{table}_before_sync_{stamp}"
            cur.execute(
                f"SELECT * INTO {_q(dst_db)}.dbo.{_q(backup_name)} "
                f"FROM {_q(dst_db)}.dbo.{_q(table)}"
            )
            backup_table = f"{dst_db}.dbo.{backup_name}"

        src_cols = {c["name"]: c for c in _columns(cur, src_db, table)}
        dst_cols = [
            c for c in _columns(cur, dst_db, table)
            if not c["computed"] and c["name"] in src_cols
        ]
        if not dst_cols:
            raise RuntimeError("No compatible CB_Info columns to sync")
        col_list = ", ".join(_q(c["name"]) for c in dst_cols)
        cur.execute(f"DELETE FROM {_q(dst_db)}.dbo.{_q(table)}")
        cur.execute(
            f"INSERT INTO {_q(dst_db)}.dbo.{_q(table)} ({col_list}) "
            f"SELECT {col_list} FROM {_q(src_db)}.dbo.{_q(table)}"
        )
        inserted = int(cur.rowcount or 0)
        target_after = _count(cur, dst_db, table)
        cur.execute(f"SELECT MAX(UpdateDate) FROM {_q(dst_db)}.dbo.{_q(table)}")
        max_update = cur.fetchone()[0]
        conn.commit()
    return TableSyncResult(
        table=table,
        source_rows=source_rows,
        target_rows_before=target_before,
        target_rows_after=target_after,
        inserted=inserted,
        backup_table=backup_table,
        max_update_date=str(max_update) if max_update else None,
    )
