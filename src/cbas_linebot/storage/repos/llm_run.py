"""LLMRun repository."""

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
    purpose: str,
    line_id: str | None = None,
    cusid: str | None = None,
    task_id: int | None = None,
    model: str | None = None,
    prompt_version: str | None = None,
    input_data: Any = None,
    output_data: Any = None,
    tool_calls: Any = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    latency_ms: int | None = None,
    error: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.LLMRun
                (Purpose, LineID, CUSID, TaskID, Model, PromptVersion,
                 InputJson, OutputJson, ToolCallsJson,
                 TokensIn, TokensOut, LatencyMs, Error)
            OUTPUT INSERTED.RunID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                purpose,
                line_id,
                cusid,
                task_id,
                model,
                prompt_version,
                _dumps(input_data),
                _dumps(output_data),
                _dumps(tool_calls),
                tokens_in,
                tokens_out,
                latency_ms,
                error,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert(**kwargs) -> int:
    return await run_blocking(_insert, **kwargs)
