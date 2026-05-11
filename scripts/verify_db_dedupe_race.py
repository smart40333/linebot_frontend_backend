"""DB-backed integration verification for atomic webhook dedupe.

Runs against the **live** CBAS_LineBot DB but ONLY writes test-marker rows
that match the patterns below. No production data is read or printed.

Test markers (DBA-greppable):
    LineID         : U_DRY_DB_RACE_{run_id}
    CUSID          : E_DRYRUN
    CUSNAME        : DRY_RUN_TEST
    LineMessageID  : m_db_race_{run_id}_{seq}
    Content        : DRY_RUN_DB_DEDUPE_TEST

Test A — MessageLog claim race
    Two concurrent threads call `claim_user_message` with the same
    LineMessageID. The filtered unique index `UX_MessageLog_LineMessageID_User`
    must allow exactly one INSERT to succeed; the other must hit
    pyodbc.IntegrityError and return (None, True).

Test B — OrderLog idempotency unique index
    Insert two OrderLog rows with the SAME LineMessageID and Status='generated'.
    Index `UX_OrderLog_LineMessageID_Generated` must reject the second.
    A separate insert of Status='write_failed' must NOT be blocked
    (allowed to coexist by design — it does not own the CSV).

This script does NOT clean up its rows. The test markers above let the DBA
locate them with a single `WHERE` clause if removal is required.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import os
import sys
import time
from datetime import datetime

import pyodbc

PROJECT_SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, os.path.abspath(PROJECT_SRC))

from cbas_linebot.core.config import settings  # noqa: E402
from cbas_linebot.storage.repos import message_log  # noqa: E402

OK = "[OK]"
FAIL = "[FAIL]"


def _conn() -> pyodbc.Connection:
    return pyodbc.connect(**settings.linebot_db_conn_kwargs)


def _now_id() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S")


def _insert_orderlog_direct(
    *,
    line_id: str,
    cusid: str,
    line_message_id: str,
    status: str,
    serial: str,
) -> tuple[bool, str]:
    """Direct INSERT into OrderLog. Returns (ok, info)."""
    sql = """
        INSERT INTO dbo.OrderLog
            (TaskID, LineID, CUSID, CUSNAME, SecurityCode, SecurityName,
             BS, Quantity, Price, Serial, CsvPath, Status, Error,
             SourceMessage, LineMessageID)
        VALUES (NULL, ?, ?, 'DRY_RUN_TEST', 'TEST_CODE', 'TEST_NAME',
                'B', 1, 1.0, ?, NULL, ?, NULL, 'DRY_RUN_DB_DEDUPE_TEST', ?)
    """
    try:
        with _conn() as conn:
            cur = conn.cursor()
            cur.execute(sql, (line_id, cusid, serial, status, line_message_id))
            conn.commit()
        return True, "inserted"
    except pyodbc.IntegrityError as exc:
        return False, f"IntegrityError: {str(exc)[:120]}"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:160]}"


def _count_messagelog_user(line_message_id: str) -> int:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM dbo.MessageLog "
            "WHERE LineMessageID = ? AND Role = 'user'",
            (line_message_id,),
        )
        return int(cur.fetchone()[0])


def _count_orderlog_generated(line_message_id: str) -> int:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM dbo.OrderLog "
            "WHERE LineMessageID = ? AND Status = 'generated'",
            (line_message_id,),
        )
        return int(cur.fetchone()[0])


def _count_orderlog_total(line_message_id: str) -> int:
    with _conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM dbo.OrderLog WHERE LineMessageID = ?",
            (line_message_id,),
        )
        return int(cur.fetchone()[0])


def test_a_messagelog_race(run_id: str) -> bool:
    """Two concurrent claim_user_message calls with same LineMessageID."""
    print("\n# Test A — MessageLog claim race")
    line_id = f"U_DRY_DB_RACE_{run_id}"
    line_message_id = f"m_db_race_{run_id}_A"
    print(f"  marker: line_id={line_id} line_message_id={line_message_id}")

    def attempt(_i: int) -> tuple[int | None, bool]:
        # Sync wrapper around the sync `_claim_user_message` (the async API
        # just wraps it via run_blocking; we use the underlying sync impl
        # directly here so threads truly race at the DB level).
        return message_log._claim_user_message(
            line_id=line_id, cusid="E_DRYRUN", cusname="DRY_RUN_TEST",
            content="DRY_RUN_DB_DEDUPE_TEST",
            task_id=None, line_message_id=line_message_id,
        )

    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, range(2)))

    winners = [r for r in results if r[1] is False]
    losers = [r for r in results if r[1] is True]
    print(f"  results: winners={len(winners)} losers={len(losers)}")

    rows = _count_messagelog_user(line_message_id)
    print(f"  DB rows for Role=user, LineMessageID={line_message_id} → {rows}")

    ok = (
        len(winners) == 1
        and len(losers) == 1
        and winners[0][0] is not None
        and losers[0][0] is None
        and rows == 1
    )
    print(f"  {OK if ok else FAIL} exactly 1 winner, 1 duplicate, 1 row in DB")
    return ok


def test_b_orderlog_unique_index(run_id: str) -> bool:
    """OrderLog filtered unique index on (LineMessageID) WHERE Status='generated'."""
    print("\n# Test B — OrderLog filtered unique index")
    line_id = f"U_DRY_DB_RACE_{run_id}"
    line_message_id = f"m_db_race_{run_id}_B"
    print(f"  marker: line_id={line_id} line_message_id={line_message_id}")

    serial1 = f"{datetime.now().strftime('%Y%m%d')}99001"
    ok1, info1 = _insert_orderlog_direct(
        line_id=line_id, cusid="E_DRYRUN", line_message_id=line_message_id,
        status="generated", serial=serial1,
    )
    print(f"  insert#1 generated → ok={ok1} ({info1})")

    serial2 = f"{datetime.now().strftime('%Y%m%d')}99002"
    ok2, info2 = _insert_orderlog_direct(
        line_id=line_id, cusid="E_DRYRUN", line_message_id=line_message_id,
        status="generated", serial=serial2,
    )
    print(f"  insert#2 generated → ok={ok2} ({info2})")

    serial3 = f"{datetime.now().strftime('%Y%m%d')}99003"
    ok3, info3 = _insert_orderlog_direct(
        line_id=line_id, cusid="E_DRYRUN", line_message_id=line_message_id,
        status="write_failed", serial=serial3,
    )
    print(f"  insert#3 write_failed → ok={ok3} ({info3})")

    generated_count = _count_orderlog_generated(line_message_id)
    total_count = _count_orderlog_total(line_message_id)
    print(f"  DB OrderLog rows: generated={generated_count} total={total_count}")

    ok = (
        ok1 is True
        and ok2 is False           # second 'generated' must be blocked
        and "IntegrityError" in info2
        and ok3 is True            # write_failed allowed alongside generated
        and generated_count == 1
        and total_count == 2
    )
    print(
        f"  {OK if ok else FAIL} index allowed exactly 1 'generated' + "
        f"non-blocking 'write_failed'"
    )
    return ok


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--run-id", default=_now_id(),
        help="Override run identifier (default: timestamp)",
    )
    args = parser.parse_args()

    run_id = args.run_id
    print(f"DB integration verify — run_id={run_id}")
    print(f"  DB host: configured via .env (not printed)")
    print(f"  DB name: {settings.linebot_db_name}")

    started = time.time()
    a_ok = test_a_messagelog_race(run_id)
    b_ok = test_b_orderlog_unique_index(run_id)
    print(f"\nElapsed: {time.time() - started:.2f}s")

    print("\n# Summary")
    print(f"  {OK if a_ok else FAIL} A. MessageLog claim race")
    print(f"  {OK if b_ok else FAIL} B. OrderLog filtered unique index")
    print(
        "\n  Test markers written (greppable for cleanup):\n"
        f"    MessageLog: LineMessageID = m_db_race_{run_id}_A,  Role='user',\n"
        f"                CUSID='E_DRYRUN', CUSNAME='DRY_RUN_TEST',\n"
        f"                Content='DRY_RUN_DB_DEDUPE_TEST'\n"
        f"    OrderLog:   LineMessageID = m_db_race_{run_id}_B,\n"
        f"                CUSID='E_DRYRUN', SourceMessage='DRY_RUN_DB_DEDUPE_TEST'\n"
    )

    return 0 if (a_ok and b_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
