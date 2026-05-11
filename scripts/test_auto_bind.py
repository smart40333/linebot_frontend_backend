"""Smoke test: insert a fake customer that matches the pending row,
trigger pending_match_all, verify auto-bind worked end-to-end.

Run:
    python scripts/test_auto_bind.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx
import pyodbc

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

# Force utf-8 stdout for Chinese console output
try:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
except Exception:
    pass

from cbas_linebot.core.config import settings  # noqa: E402

ADMIN = "http://127.0.0.1:8002"
TEST_CUSID   = "TEST_WANGYIYI"
TEST_CUSNAME = "王一二"
TEST_EMAIL   = "abc@abc.com"


def db():
    return pyodbc.connect(**settings.linebot_db_conn_kwargs)


def step(label: str) -> None:
    print(f"\n=== {label} ===")


def show_pending() -> None:
    r = httpx.get(f"{ADMIN}/api/identity/pending", timeout=5)
    rows = r.json().get("rows", [])
    print(f"  pending rows: {len(rows)}")
    for row in rows:
        print(f"    LineID={row['LineID']}  Name={row['Name']}  Email={row['Email']}")


def show_unbound() -> None:
    r = httpx.get(f"{ADMIN}/api/identity/unbound", timeout=5)
    users = r.json().get("users", [])
    print(f"  unbound users: {len(users)}")
    for u in users:
        print(f"    line_id={u['line_id']}  display={u['display_name']}")


def show_db_target() -> None:
    with db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT CUSID, CUSNAME, Email, LineID FROM dbo.LineID "
            "WHERE CUSNAME = ? AND Email = ?",
            (TEST_CUSNAME, TEST_EMAIL),
        )
        rows = cur.fetchall()
        if not rows:
            print("  (no rows in LineID matching CUSNAME+Email yet)")
        for r in rows:
            print(f"    CUSID={r[0]}  CUSNAME={r[1]}  Email={r[2]}  LineID={r[3]!r}")


def insert_test_row() -> None:
    with db() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM dbo.LineID WHERE CUSID = ?", (TEST_CUSID,)
        )
        if cur.fetchone()[0]:
            cur.execute("DELETE FROM dbo.LineID WHERE CUSID = ?", (TEST_CUSID,))
            print(f"  cleaned up old test row CUSID={TEST_CUSID}")
        cur.execute(
            """
            INSERT INTO dbo.LineID (CUSID, CUSNAME, Email, IPO_Info, ready_to_pay)
            VALUES (?, ?, ?, 'Off', 'Off')
            """,
            (TEST_CUSID, TEST_CUSNAME, TEST_EMAIL),
        )
        conn.commit()
        print(f"  inserted CUSID={TEST_CUSID} CUSNAME={TEST_CUSNAME} "
              f"Email={TEST_EMAIL} LineID=NULL")


def trigger_match() -> dict:
    r = httpx.post(f"{ADMIN}/api/identity/pending/match", timeout=10)
    return r.json()


def cleanup() -> None:
    with db() as conn:
        cur = conn.cursor()
        # set LineID back to NULL so a re-run is idempotent (but keep the row
        # so the user can see in dashboard if they want).  Pass --cleanup to
        # actually delete.
        cur.execute(
            "UPDATE dbo.LineID SET LineID = NULL WHERE CUSID = ?", (TEST_CUSID,)
        )
        conn.commit()


def main() -> None:
    do_cleanup = "--cleanup" in sys.argv

    step("STEP 1 — current state")
    show_pending()
    show_unbound()
    show_db_target()

    step("STEP 2 — insert test customer (CUSNAME+Email matching the pending)")
    insert_test_row()
    show_db_target()

    step("STEP 3 — trigger /api/identity/pending/match")
    res = trigger_match()
    print(f"  result: {res}")

    step("STEP 4 — final state")
    show_pending()
    show_unbound()
    show_db_target()

    if do_cleanup:
        step("CLEANUP — unbinding test row")
        cleanup()
        show_db_target()
    else:
        print("\n(re-run with --cleanup to unbind the test row)")


if __name__ == "__main__":
    main()
