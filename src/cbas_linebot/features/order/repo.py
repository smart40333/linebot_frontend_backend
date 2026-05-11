"""Order feature repo: OrderLog + CB_Info."""

from __future__ import annotations

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


# ---------- OrderLog -----------------------------------------------------

def _insert_order_log(
    *,
    task_id: int | None,
    line_id: str | None,
    cusid: str | None,
    cusname: str | None,
    security_code: str | None,
    security_name: str | None,
    bs: str | None,
    quantity: int | None,
    price: float | None,
    serial: str | None,
    csv_path: str | None,
    status: str,
    error: str | None = None,
    source_message: str | None = None,
    line_message_id: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.OrderLog
                (TaskID, LineID, CUSID, CUSNAME, SecurityCode, SecurityName,
                 BS, Quantity, Price, Serial, CsvPath, Status, Error,
                 SourceMessage, LineMessageID)
            OUTPUT INSERTED.OrderLogID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task_id, line_id, cusid, cusname,
                security_code, security_name, bs, quantity, price,
                serial, csv_path, status, error, source_message,
                line_message_id,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert_order_log(**kwargs) -> int:
    return await run_blocking(_insert_order_log, **kwargs)


def _generated_order_for_message(line_message_id: str) -> dict | None:
    """Return the existing 'generated' OrderLog row for this LINE message (if any).
    Used by the order handler to short-circuit duplicate webhook retries."""
    if not line_message_id:
        return None
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 OrderLogID, CUSID, SecurityCode, BS, Quantity, Price,
                         Serial, CsvPath, Status, CreatedAt
            FROM dbo.OrderLog
            WHERE LineMessageID = ? AND Status = 'generated'
            ORDER BY CreatedAt DESC
            """,
            (line_message_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        cols = [c[0] for c in cur.description]
        return dict(zip(cols, row))


async def generated_order_for_message(line_message_id: str) -> dict | None:
    return await run_blocking(_generated_order_for_message, line_message_id)


def _list_orders(cusid: str | None = None, limit: int = 100) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        if cusid:
            cur.execute(
                f"""
                SELECT TOP ({int(limit)}) OrderLogID, CUSID, CUSNAME, SecurityCode,
                       SecurityName, BS, Quantity, Price, Serial, CsvPath, Status, CreatedAt
                FROM dbo.OrderLog WHERE CUSID = ? ORDER BY CreatedAt DESC
                """,
                (cusid,),
            )
        else:
            cur.execute(
                f"""
                SELECT TOP ({int(limit)}) OrderLogID, CUSID, CUSNAME, SecurityCode,
                       SecurityName, BS, Quantity, Price, Serial, CsvPath, Status, CreatedAt
                FROM dbo.OrderLog ORDER BY CreatedAt DESC
                """
            )
        return rows_as_dicts(cur)


async def list_orders(cusid: str | None = None, limit: int = 100) -> list[dict]:
    return await run_blocking(_list_orders, cusid, limit)


# ---------- CB_Info ------------------------------------------------------

def _get_cb_list() -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT CodeKey AS Code, CAST([名稱] AS NVARCHAR(200)) AS Name
            FROM dbo.CB_Info
            WHERE CodeKey IS NOT NULL AND CodeKey <> ''
            ORDER BY CodeKey
            """
        )
        rows = cur.fetchall()
    return [{"code": (r[0] or "").strip(), "name": (r[1] or "").strip()} for r in rows]


async def get_cb_list() -> list[dict]:
    return await run_blocking(_get_cb_list)


def _find_by_code(code: str) -> dict | None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 CodeKey AS Code, CAST([名稱] AS NVARCHAR(200)) AS Name
            FROM dbo.CB_Info
            WHERE CodeKey = ?
            """,
            (code,),
        )
        row = cur.fetchone()
    if not row:
        return None
    return {"code": (row[0] or "").strip(), "name": (row[1] or "").strip()}


async def find_by_code(code: str) -> dict | None:
    return await run_blocking(_find_by_code, code)


def _fuzzy_search_cb(query: str, limit: int = 5) -> list[dict]:
    """LIKE-based fuzzy lookup over CB_Info by code (CodeKey) or 名稱.

    Used when the customer typed a CB nickname / partial code that didn't
    resolve via exact match — we surface candidates and ask them to confirm.
    """
    q = (query or "").strip()
    if not q:
        return []
    pat = f"%{q}%"
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT TOP ({int(limit)})
                   CodeKey AS Code,
                   CAST([名稱] AS NVARCHAR(200)) AS Name
            FROM dbo.CB_Info
            WHERE CodeKey IS NOT NULL AND CodeKey <> ''
              AND (CodeKey LIKE ? OR CAST([名稱] AS NVARCHAR(200)) LIKE ?)
            ORDER BY
                CASE WHEN CodeKey = ? THEN 0
                     WHEN CodeKey LIKE ? THEN 1
                     ELSE 2 END,
                CodeKey
            """,
            (pat, pat, q, f"{q}%"),
        )
        rows = cur.fetchall()
    return [
        {"code": (r[0] or "").strip(), "name": (r[1] or "").strip()}
        for r in rows
    ]


async def fuzzy_search_cb(query: str, limit: int = 5) -> list[dict]:
    return await run_blocking(_fuzzy_search_cb, query, limit)
