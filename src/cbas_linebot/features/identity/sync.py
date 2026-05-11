"""AS/400 → CBAS_LineBot.dbo.LineID daily sync + retry pending matches.

Logic
─────
1. Pull `FSPFLIB.FSPCS0M WHERE CBASCODE='Y'` (CBAS customer master)
2. Stage rows into a temp table on the SQL Server side
3. MERGE into dbo.LineID:
   - WHEN MATCHED  → UPDATE CUSNAME / Email / CELLPHONE only
                     (preserve LineID column — never clobber a binding!)
   - WHEN NOT MATCHED → INSERT new (CUSID, CUSNAME, Email, CELLPHONE, NULL LineID)
4. After sync, retry every Pending_Identify row via pending_match_all()
   so any newly-arrived customer who messaged the bot earlier gets bound.

Run manually:
    python -m cbas_linebot.features.identity.sync
"""

from __future__ import annotations

import asyncio
import logging
import sys
import time
from dataclasses import dataclass

import pyodbc

from cbas_linebot.core.config import settings
from cbas_linebot.features.identity import repo
from cbas_linebot.storage import db_as400

# Make Chinese names print on Windows console.
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

log = logging.getLogger(__name__)


@dataclass
class SyncResult:
    pulled: int          # rows fetched from AS400
    inserted: int        # new CUSIDs added
    updated: int         # existing CUSIDs refreshed
    matched_pending: int # pending rows auto-bound after sync
    elapsed_ms: int


def _stage_and_merge(rows: list[tuple[str, str, str, str]]) -> tuple[int, int]:
    """Stage → MERGE; return (inserted, updated). Uses OUTPUT $action into #tally."""
    if not rows:
        return 0, 0

    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs, autocommit=False)
    try:
        cur = conn.cursor()
        cur.fast_executemany = True

        cur.execute("IF OBJECT_ID('tempdb..#stg_cust') IS NOT NULL DROP TABLE #stg_cust")
        cur.execute(
            """
            CREATE TABLE #stg_cust (
                CUSID NVARCHAR(20) NOT NULL,
                CUSNAME NVARCHAR(255) NULL,
                Email NVARCHAR(255) NULL,
                CELLPHONE NVARCHAR(255) NULL
            )
            """
        )
        cur.executemany(
            "INSERT INTO #stg_cust (CUSID, CUSNAME, Email, CELLPHONE) VALUES (?, ?, ?, ?)",
            rows,
        )
        cur.execute(
            "IF OBJECT_ID('tempdb..#tally') IS NOT NULL DROP TABLE #tally"
        )
        cur.execute("CREATE TABLE #tally (action NVARCHAR(10))")
        cur.execute(
            """
            MERGE dbo.LineID AS T
            USING #stg_cust AS S
            ON T.CUSID = S.CUSID
            WHEN MATCHED AND (
                ISNULL(T.CUSNAME,N'')   <> ISNULL(S.CUSNAME,N'')
                OR ISNULL(T.Email,N'')   <> ISNULL(S.Email,N'')
                OR ISNULL(T.CELLPHONE,N'') <> ISNULL(S.CELLPHONE,N'')
            ) THEN UPDATE SET
                CUSNAME   = S.CUSNAME,
                Email     = S.Email,
                CELLPHONE = S.CELLPHONE
            WHEN NOT MATCHED BY TARGET THEN
                INSERT (CUSID, CUSNAME, Email, CELLPHONE, IPO_Info, ready_to_pay)
                VALUES (S.CUSID, S.CUSNAME, S.Email, S.CELLPHONE, 'Off', 'Off')
            OUTPUT $action INTO #tally;
            """
        )
        cur.execute("SELECT action, COUNT(*) FROM #tally GROUP BY action")
        inserted = updated = 0
        for action, n in cur.fetchall():
            if action == "INSERT":
                inserted = int(n)
            elif action == "UPDATE":
                updated = int(n)
        conn.commit()
    finally:
        conn.close()
    return inserted, updated


async def sync_from_as400(retry_pending: bool = True) -> SyncResult:
    """Pull AS400 customer master → LineID; optionally retry pending matches."""
    started = time.perf_counter()

    log.info("AS400 sync: fetching CBAS customer master…")
    rows = await db_as400.run_blocking(db_as400.fetch_cbas_customers)
    log.info("AS400 sync: pulled %d rows", len(rows))

    inserted, updated = await asyncio.to_thread(_stage_and_merge, rows)
    log.info("AS400 sync: inserted=%d updated=%d", inserted, updated)

    matched = 0
    if retry_pending:
        pending = await repo.pending_match_all()
        matched = len(pending)
        log.info("Pending retry: %d auto-bound", matched)

    elapsed = int((time.perf_counter() - started) * 1000)
    return SyncResult(
        pulled=len(rows),
        inserted=inserted,
        updated=updated,
        matched_pending=matched,
        elapsed_ms=elapsed,
    )


async def _main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    res = await sync_from_as400()
    print(
        f"\nSync done in {res.elapsed_ms} ms\n"
        f"  pulled         = {res.pulled}\n"
        f"  inserted       = {res.inserted}\n"
        f"  updated        = {res.updated}\n"
        f"  matched_pending= {res.matched_pending}\n"
    )


if __name__ == "__main__":
    asyncio.run(_main())
