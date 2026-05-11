"""HandoffLog repository."""

from __future__ import annotations

from cbas_linebot.storage.db_linebot import connect, run_blocking


def _insert(
    *,
    task_id: int | None,
    line_id: str | None,
    cusid: str | None,
    reason: str | None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.HandoffLog (TaskID, LineID, CUSID, Reason)
            OUTPUT INSERTED.HandoffID
            VALUES (?, ?, ?, ?)
            """,
            (task_id, line_id, cusid, reason),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert(**kwargs) -> int:
    return await run_blocking(_insert, **kwargs)
