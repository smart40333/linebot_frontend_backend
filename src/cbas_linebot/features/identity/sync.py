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


def _linebot_conn():
    return pyodbc.connect(**settings.linebot_db_conn_kwargs, autocommit=False)


def _rows_as_dicts(cursor) -> list[dict]:
    cols = [c[0] for c in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def ensure_sync_run_log_table() -> None:
    """Create the append-only sync run log table if needed."""
    ddl = """
    IF OBJECT_ID('dbo.IdentitySyncRunLog', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.IdentitySyncRunLog (
            RunID BIGINT IDENTITY(1,1) PRIMARY KEY,
            Source NVARCHAR(64) NOT NULL,
            TriggerName NVARCHAR(32) NOT NULL,
            Status NVARCHAR(16) NOT NULL,
            StartedAt DATETIME2 NOT NULL CONSTRAINT DF_IdentitySyncRunLog_StartedAt DEFAULT SYSUTCDATETIME(),
            FinishedAt DATETIME2 NULL,
            Pulled INT NULL,
            Inserted INT NULL,
            Updated INT NULL,
            MatchedPending INT NULL,
            ElapsedMs INT NULL,
            ErrorText NVARCHAR(MAX) NULL
        );
    END
    """
    with _linebot_conn() as conn:
        cur = conn.cursor()
        cur.execute(ddl)
        conn.commit()


def start_sync_run(source: str = "as400_lineid", trigger: str = "manual") -> int | None:
    """Insert a running sync-log row and return RunID.

    Logging must never block the sync itself: if the table cannot be created or
    written, return None and let the sync continue.
    """
    try:
        ensure_sync_run_log_table()
        with _linebot_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO dbo.IdentitySyncRunLog (Source, TriggerName, Status)
                OUTPUT INSERTED.RunID
                VALUES (?, ?, N'running')
                """,
                (source, trigger),
            )
            run_id = int(cur.fetchone()[0])
            conn.commit()
            return run_id
    except Exception:
        log.exception("failed to start IdentitySyncRunLog row")
        return None


def finish_sync_run(
    run_id: int | None,
    *,
    status: str,
    pulled: int | None = None,
    inserted: int | None = None,
    updated: int | None = None,
    matched_pending: int | None = None,
    elapsed_ms: int | None = None,
    error: str | None = None,
) -> None:
    if run_id is None:
        return
    try:
        ensure_sync_run_log_table()
        with _linebot_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                UPDATE dbo.IdentitySyncRunLog
                SET Status = ?, FinishedAt = SYSUTCDATETIME(), Pulled = ?, Inserted = ?,
                    Updated = ?, MatchedPending = ?, ElapsedMs = ?, ErrorText = ?
                WHERE RunID = ?
                """,
                (
                    status,
                    pulled,
                    inserted,
                    updated,
                    matched_pending,
                    elapsed_ms,
                    (error or None),
                    run_id,
                ),
            )
            conn.commit()
    except Exception:
        log.exception("failed to finish IdentitySyncRunLog row run_id=%s", run_id)


def latest_sync_run() -> dict | None:
    try:
        ensure_sync_run_log_table()
        with _linebot_conn() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT TOP 1 RunID, Source, TriggerName, Status, StartedAt, FinishedAt,
                       Pulled, Inserted, Updated, MatchedPending, ElapsedMs, ErrorText
                FROM dbo.IdentitySyncRunLog
                ORDER BY StartedAt DESC, RunID DESC
                """
            )
            row = cur.fetchone()
            if not row:
                return None
            cols = [c[0] for c in cur.description]
            return dict(zip(cols, row))
    except Exception:
        log.exception("failed to read latest IdentitySyncRunLog row")
        return None


def build_sync_dry_run_status(sample_limit: int = 8) -> dict:
    """Read-only Dashboard status comparing AS/400, LineID, and pending rows.

    No writes, no binding, no customer push. This reads AS/400 directly so the
    operator can see whether CBAS_LineBot.dbo.LineID is stale before running a
    write-capable sync.
    """
    as400_rows = db_as400.fetch_cbas_customers()
    as400_by_cusid = {r[0]: {"CUSNAME": r[1], "Email": r[2], "CELLPHONE": r[3]} for r in as400_rows}
    as400_identity: dict[tuple[str, str], list[str]] = {}
    for cusid, name, email, _cell in as400_rows:
        as400_identity.setdefault(((name or "").strip(), (email or "").strip().lower()), []).append(cusid)

    with _linebot_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT CUSID, CUSNAME, Email, CELLPHONE, LineID FROM dbo.LineID")
        line_rows = _rows_as_dicts(cur)
        line_by_cusid = {str(r["CUSID"]).strip(): r for r in line_rows if r.get("CUSID")}
        cur.execute(
            """
            SELECT PendingID, LineID, Name, Email, CreatedAt
            FROM dbo.Pending_Identify
            ORDER BY CreatedAt DESC
            """
        )
        pendings = _rows_as_dicts(cur)

    missing = [cusid for cusid in as400_by_cusid if cusid not in line_by_cusid]
    changed = []
    for cusid, src in as400_by_cusid.items():
        dst = line_by_cusid.get(cusid)
        if not dst:
            continue
        diffs = [
            k for k in ("CUSNAME", "Email", "CELLPHONE")
            if str(dst.get(k) or "").strip() != str(src.get(k) or "").strip()
        ]
        if diffs:
            changed.append({"cusid": cusid, "diffs": diffs, "bound": bool(dst.get("LineID"))})

    would_bind = []
    already_bound = []
    no_match = 0
    for p in pendings:
        key = ((p.get("Name") or "").strip(), (p.get("Email") or "").strip().lower())
        cusids = as400_identity.get(key, [])
        if len(cusids) != 1:
            no_match += 1
            continue
        cusid = cusids[0]
        line_row = line_by_cusid.get(cusid)
        item = {"pending_id": p.get("PendingID"), "name": p.get("Name"), "cusid": cusid}
        if line_row is None or not line_row.get("LineID"):
            would_bind.append(item)
        else:
            already_bound.append(item)

    return {
        "as400_customer_count": len(as400_rows),
        "lineid_customer_count": len(line_rows),
        "lineid_missing_from_as400_count": len(missing),
        "lineid_changed_from_as400_count": len(changed),
        "pending_count": len(pendings),
        "pending_would_bind_after_sync_count": len(would_bind),
        "pending_already_bound_match_count": len(already_bound),
        "pending_no_unique_as400_match_count": no_match,
        "sample_missing_cusids": missing[:sample_limit],
        "sample_would_bind": would_bind[:sample_limit],
        "sample_already_bound": already_bound[:sample_limit],
        "sample_changed": changed[:sample_limit],
        "latest_sync_run": latest_sync_run(),
    }


def _stage_and_merge(rows: list[tuple[str, str, str, str]]) -> tuple[int, int]:
    """Stage → MERGE; return (inserted, updated). Uses OUTPUT $action into #tally."""
    if not rows:
        return 0, 0

    conn = _linebot_conn()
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


async def sync_from_as400(retry_pending: bool = True, trigger: str = "manual") -> SyncResult:
    """Pull AS400 customer master → LineID; optionally retry pending matches."""
    started = time.perf_counter()
    run_id = start_sync_run(source="as400_lineid", trigger=trigger)

    try:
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
        finish_sync_run(
            run_id,
            status="success",
            pulled=len(rows),
            inserted=inserted,
            updated=updated,
            matched_pending=matched,
            elapsed_ms=elapsed,
        )
        return SyncResult(
            pulled=len(rows),
            inserted=inserted,
            updated=updated,
            matched_pending=matched,
            elapsed_ms=elapsed,
        )
    except Exception as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        finish_sync_run(run_id, status="failed", elapsed_ms=elapsed, error=str(exc))
        raise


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
