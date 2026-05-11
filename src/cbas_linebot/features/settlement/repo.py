"""Settlement relay repository (SettlementRelay table)."""

from __future__ import annotations

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


def _insert(
    *,
    task_id: int | None,
    line_id: str | None,
    cusid: str | None,
    cusname: str | None,
    category: str,
    summary: str | None,
    original_text: str | None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.SettlementRelay
                (TaskID, LineID, CUSID, CUSNAME, Category, Summary, OriginalText)
            OUTPUT INSERTED.RelayID
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (task_id, line_id, cusid, cusname, category, summary, original_text),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert(**kwargs) -> int:
    return await run_blocking(_insert, **kwargs)


def _mark_sent(relay_id: int, response: str | None) -> None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.SettlementRelay
            SET TeamsStatus = 'sent', TeamsResponse = ?, SentAt = GETDATE()
            WHERE RelayID = ?
            """,
            (response, relay_id),
        )
        conn.commit()


async def mark_sent(relay_id: int, response: str | None = None) -> None:
    return await run_blocking(_mark_sent, relay_id, response)


def _mark_failed(relay_id: int, response: str | None) -> None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.SettlementRelay
            SET TeamsStatus = 'failed', TeamsResponse = ?
            WHERE RelayID = ?
            """,
            (response, relay_id),
        )
        conn.commit()


async def mark_failed(relay_id: int, response: str | None = None) -> None:
    return await run_blocking(_mark_failed, relay_id, response)


def _list_relays(status: str | None = None, limit: int = 100) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        if status:
            cur.execute(
                f"""
                SELECT TOP ({int(limit)}) RelayID, LineID, CUSID, CUSNAME, Category,
                       Summary, OriginalText, TeamsStatus, CreatedAt, SentAt
                FROM dbo.SettlementRelay
                WHERE TeamsStatus = ?
                ORDER BY CreatedAt DESC
                """,
                (status,),
            )
        else:
            cur.execute(
                f"""
                SELECT TOP ({int(limit)}) RelayID, LineID, CUSID, CUSNAME, Category,
                       Summary, OriginalText, TeamsStatus, CreatedAt, SentAt
                FROM dbo.SettlementRelay
                ORDER BY CreatedAt DESC
                """
            )
        return rows_as_dicts(cur)


async def list_relays(status: str | None = None, limit: int = 100) -> list[dict]:
    return await run_blocking(_list_relays, status, limit)
