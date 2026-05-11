"""ToolCallLog repository."""

from __future__ import annotations

import json
from typing import Any

from cbas_linebot.storage.db_linebot import connect, run_blocking


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _insert(
    *,
    tool_name: str,
    line_id: str | None = None,
    cusid: str | None = None,
    task_id: int | None = None,
    args: Any = None,
    result: Any = None,
    ok: bool = True,
    error: str | None = None,
    latency_ms: int | None = None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.ToolCallLog
                (LineID, CUSID, TaskID, ToolName, ArgsJson, ResultJson,
                 Ok, Error, LatencyMs)
            OUTPUT INSERTED.ToolCallID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                line_id,
                cusid,
                task_id,
                tool_name,
                _dumps(args),
                _dumps(result),
                1 if ok else 0,
                error,
                latency_ms,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert(**kwargs) -> int:
    return await run_blocking(_insert, **kwargs)
