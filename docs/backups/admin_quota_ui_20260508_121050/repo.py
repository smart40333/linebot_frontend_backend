"""Quota inquiry repository.

- Quota_Asking: legacy schema (Date/CUSID/Name/Underlying/HowMany/...) — back office reads this
- QuotaInquiryLog: bot-side audit row
"""

from __future__ import annotations

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


def _insert_log(
    *,
    task_id: int | None,
    line_id: str | None,
    cusid: str | None,
    security_code: str | None,
    security_name: str | None,
    quantity: int | None,
    status: str,
    error: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.QuotaInquiryLog
                (TaskID, LineID, CUSID, SecurityCode, SecurityName, Quantity, Status, Error)
            OUTPUT INSERTED.QuotaLogID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (task_id, line_id, cusid, security_code, security_name, quantity, status, error),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert_log(**kwargs) -> int:
    return await run_blocking(_insert_log, **kwargs)


def _insert_quota_asking(
    *,
    cusid: str,
    name: str,
    underlying: str,
    how_many: int,
    chat: str | None = None,
    underlying_name: str | None = None,
) -> int:
    """INSERT a new row into Quota_Asking (the back office expects each ask as a new row)."""
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.Quota_Asking
                (Date, CUSID, Name, Underlying, HowMany, Chat, UnderlyingName)
            OUTPUT INSERTED.ID
            VALUES (CAST(GETDATE() AS DATE), ?, ?, ?, ?, ?, ?)
            """,
            (cusid, name, underlying, how_many, chat, underlying_name),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert_quota_asking(**kwargs) -> int:
    return await run_blocking(_insert_quota_asking, **kwargs)


def _quota_today() -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT [Date], [CUSID], [Name], [Underlying],
                   ISNULL([UnderlyingName], [Underlying]) AS UnderlyingName,
                   [HowMany], [Chat]
            FROM dbo.Quota_Asking
            WHERE [Date] >= CAST(GETDATE() AS DATE)
              AND [Date] <  DATEADD(day, 1, CAST(GETDATE() AS DATE))
              AND ISNULL([Underlying], '') <> ''
            ORDER BY [Underlying], [Date] DESC
            """
        )
        return rows_as_dicts(cur)


async def quota_today() -> list[dict]:
    return await run_blocking(_quota_today)


def _quota_recent(days: int = 14) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT [ID], [Date], [CUSID], [Name], [Underlying],
                   ISNULL([UnderlyingName], [Underlying]) AS UnderlyingName,
                   [HowMany], [Chat], [Comment], [ProvidedQty], [Replied]
            FROM dbo.Quota_Asking
            WHERE [Date] >= DATEADD(day, -{int(days)}, GETDATE())
              AND ISNULL([Underlying], '') <> ''
            ORDER BY [Date] DESC, [ID] DESC
            """
        )
        return rows_as_dicts(cur)


async def quota_recent(days: int = 14) -> list[dict]:
    return await run_blocking(_quota_recent, days)


def _quota_summary(days: int = 14) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT [Underlying],
                   ISNULL(MAX([UnderlyingName]), [Underlying]) AS UnderlyingName,
                   SUM(ISNULL([HowMany], 0)) AS TotalQty,
                   COUNT(*) AS AskCount,
                   MAX([Date]) AS LastAskedDate,
                   COUNT(DISTINCT [CUSID]) AS CustomerCount
            FROM dbo.Quota_Asking
            WHERE [Date] >= DATEADD(day, -{int(days)}, GETDATE())
              AND ISNULL([Underlying], '') <> ''
            GROUP BY [Underlying]
            ORDER BY AskCount DESC, TotalQty DESC, [Underlying]
            """
        )
        return rows_as_dicts(cur)


async def quota_summary(days: int = 14) -> list[dict]:
    return await run_blocking(_quota_summary, days)


def _mark_quota_replied(quota_asking_id: int, provided_qty: int, comment: str) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.Quota_Asking
            SET ProvidedQty = ?, Replied = 'Y', Comment = ?
            WHERE ID = ?
            """,
            (provided_qty, comment[:1000], quota_asking_id),
        )
        rc = cur.rowcount
        conn.commit()
        return rc


async def mark_quota_replied(quota_asking_id: int, provided_qty: int, comment: str) -> int:
    return await run_blocking(_mark_quota_replied, quota_asking_id, provided_qty, comment)


def _quota_delete(cusid: str, underlying: str, date_prefix: str) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            DELETE FROM dbo.Quota_Asking
            WHERE [CUSID] = ? AND [Underlying] = ?
              AND CONVERT(VARCHAR, [Date], 120) LIKE ?
            """,
            (cusid, underlying, f"{date_prefix}%"),
        )
        rc = cur.rowcount
        conn.commit()
        return rc


async def quota_delete(cusid: str, underlying: str, date_prefix: str) -> int:
    return await run_blocking(_quota_delete, cusid, underlying, date_prefix)
