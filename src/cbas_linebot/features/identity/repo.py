"""Identity / binding repository.

Owns:
- dbo.LineID  (customer master, copied from legacy CBAS once)
- dbo.Pending_Identify  (queue of unmatched identity-verification messages)
"""

from __future__ import annotations

from cbas_linebot.storage.db_linebot import connect, row_as_dict, rows_as_dicts, run_blocking


# ---------- LineID -------------------------------------------------------

def _get_by_line_id(line_id: str) -> dict | None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 CUSID, CUSNAME, LineID, LineName, Email, code, Status,
                   AuctionNofi, IPO_Info, ready_to_pay
            FROM dbo.LineID
            WHERE LineID = ?
            """,
            (line_id,),
        )
        return row_as_dict(cur)


async def get_by_line_id(line_id: str) -> dict | None:
    return await run_blocking(_get_by_line_id, line_id)


def _get_by_cusid(cusid: str) -> dict | None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 CUSID, CUSNAME, LineID, LineName, Email, code, Status,
                   AuctionNofi, IPO_Info, ready_to_pay
            FROM dbo.LineID
            WHERE CUSID = ?
            """,
            (cusid,),
        )
        return row_as_dict(cur)


async def get_by_cusid(cusid: str) -> dict | None:
    return await run_blocking(_get_by_cusid, cusid)


def _find_by_name_email(name: str, email: str) -> list[dict]:
    """Find LineID rows where CUSNAME and Email match (used by verify_identity)."""
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT CUSID, CUSNAME, LineID, Email
            FROM dbo.LineID
            WHERE CUSNAME = ? AND Email = ?
            """,
            (name, email),
        )
        return rows_as_dicts(cur)


async def find_by_name_email(name: str, email: str) -> list[dict]:
    return await run_blocking(_find_by_name_email, name, email)


def _bind_line_id_to_cusid(line_id: str, cusid: str) -> int:
    """Set LineID column on the CUSID row, only if currently empty/null."""
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.LineID
            SET LineID = ?
            WHERE CUSID = ? AND (LineID IS NULL OR LineID = '')
            """,
            (line_id, cusid),
        )
        rc = cur.rowcount
        conn.commit()
        return rc


async def bind_line_id_to_cusid(line_id: str, cusid: str) -> int:
    return await run_blocking(_bind_line_id_to_cusid, line_id, cusid)


def _unbind(line_id: str) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE dbo.LineID SET LineID = NULL WHERE LineID = ?",
            (line_id,),
        )
        rc = cur.rowcount
        conn.commit()
        return rc


async def unbind(line_id: str) -> int:
    return await run_blocking(_unbind, line_id)


def _search(cusid: str = "", cusname: str = "") -> list[dict]:
    """Admin search by CUSID (exact) or CUSNAME (LIKE)."""
    results: list[dict] = []
    seen: set[str] = set()
    with connect() as conn:
        cur = conn.cursor()
        if cusid:
            cur.execute(
                """
                SELECT LineID, CUSID, CUSNAME, Email, CELLPHONE,
                       BNKNAME, BNKBRH, BNKACTNO, CENTERNO, ADDRESS2,
                       ISNULL(AuctionNofi,'Off') AS AuctionNofi,
                       ISNULL(IPO_Info,'Off') AS IPO_Info,
                       ISNULL(ready_to_pay,'Off') AS ready_to_pay
                FROM dbo.LineID WHERE CUSID = ?
                """,
                (cusid,),
            )
            for r in rows_as_dicts(cur):
                r["match_by"] = "CUSID"
                results.append(r)
                seen.add(r["CUSID"])
        if cusname:
            cur.execute(
                """
                SELECT LineID, CUSID, CUSNAME, Email, CELLPHONE,
                       BNKNAME, BNKBRH, BNKACTNO, CENTERNO, ADDRESS2,
                       ISNULL(AuctionNofi,'Off') AS AuctionNofi,
                       ISNULL(IPO_Info,'Off') AS IPO_Info,
                       ISNULL(ready_to_pay,'Off') AS ready_to_pay
                FROM dbo.LineID WHERE CUSNAME LIKE ?
                """,
                (f"%{cusname}%",),
            )
            for r in rows_as_dicts(cur):
                if r["CUSID"] in seen:
                    continue
                r["match_by"] = "CUSNAME"
                results.append(r)
    return results


async def search(cusid: str = "", cusname: str = "") -> list[dict]:
    return await run_blocking(_search, cusid, cusname)


def _save_push_prefs(cusid: str, push: dict) -> int:
    """Update push columns (AuctionNofi, IPO_Info, ready_to_pay) for one CUSID."""
    def to_onoff(v) -> str:
        return "On" if v in ("On", "on", "ON", 1, "1", True, "true", "True") else "Off"

    keys = ["AuctionNofi", "IPO_Info", "ready_to_pay"]
    set_clause = ", ".join(f"[{k}]=?" for k in keys)
    vals = tuple(to_onoff(push.get(k, "Off")) for k in keys) + (cusid,)
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(f"UPDATE dbo.LineID SET {set_clause} WHERE CUSID=?", vals)
        rc = cur.rowcount
        conn.commit()
        return rc


async def save_push_prefs(cusid: str, push: dict) -> int:
    return await run_blocking(_save_push_prefs, cusid, push)


# ---------- Pending_Identify --------------------------------------------

def _pending_list() -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT PendingID, LineID, Name, Email, OriginalText, CreatedAt
            FROM dbo.Pending_Identify ORDER BY CreatedAt DESC
            """
        )
        return rows_as_dicts(cur)


async def pending_list() -> list[dict]:
    return await run_blocking(_pending_list)


def _pending_get(line_id: str) -> dict | None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 PendingID, LineID, Name, Email, OriginalText, CreatedAt
            FROM dbo.Pending_Identify
            WHERE LineID = ?
            ORDER BY CreatedAt DESC, PendingID DESC
            """,
            (line_id,),
        )
        return row_as_dict(cur)


async def pending_get(line_id: str) -> dict | None:
    return await run_blocking(_pending_get, line_id)


def _pending_insert(line_id: str, name: str, email: str, original_text: str) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.Pending_Identify (LineID, Name, Email, OriginalText)
            OUTPUT INSERTED.PendingID
            VALUES (?, ?, ?, ?)
            """,
            (line_id, name, email, original_text),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def pending_insert(line_id: str, name: str, email: str, original_text: str) -> int:
    return await run_blocking(_pending_insert, line_id, name, email, original_text)


def _pending_delete(line_id: str) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM dbo.Pending_Identify WHERE LineID = ?", (line_id,))
        rc = cur.rowcount
        conn.commit()
        return rc


async def pending_delete(line_id: str) -> int:
    return await run_blocking(_pending_delete, line_id)


def _pending_delete_by_id(pending_id: int) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM dbo.Pending_Identify WHERE PendingID = ?", (pending_id,))
        rc = cur.rowcount
        conn.commit()
        return rc


async def pending_delete_by_id(pending_id: int) -> int:
    return await run_blocking(_pending_delete_by_id, pending_id)


def _pending_match_all() -> list[dict]:
    """Try to match every Pending_Identify row against LineID (CUSNAME + Email exact)
    and bind the LineID if exactly one unbound row matches. Returns successful matches."""
    matched: list[dict] = []
    with connect() as conn:
        cur = conn.cursor()
        cur.execute("SELECT LineID, Name, Email FROM dbo.Pending_Identify")
        pendings = [(r[0], r[1], r[2]) for r in cur.fetchall()]
        for line_id, name, email in pendings:
            cur.execute(
                "SELECT CUSID, LineID FROM dbo.LineID WHERE CUSNAME = ? AND Email = ?",
                (name, email),
            )
            rows = cur.fetchall()
            if len(rows) == 1 and not rows[0][1]:
                cusid = rows[0][0]
                cur.execute(
                    """
                    UPDATE dbo.LineID SET LineID = ?
                    WHERE CUSID = ? AND (LineID IS NULL OR LineID = '')
                    """,
                    (line_id, cusid),
                )
                cur.execute(
                    "DELETE FROM dbo.Pending_Identify WHERE LineID = ?",
                    (line_id,),
                )
                matched.append({"line_id": line_id, "cusid": cusid, "name": name})
        conn.commit()
    return matched


async def pending_match_all() -> list[dict]:
    return await run_blocking(_pending_match_all)
