"""MessageLog repository."""

from __future__ import annotations

import json
from typing import Any

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _insert(
    *,
    line_id: str,
    cusid: str | None,
    cusname: str | None,
    role: str,
    content: str = "",
    tool_name: str | None = None,
    tool_args: dict | None = None,
    tool_result: dict | None = None,
    task_id: int | None = None,
    line_message_id: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.MessageLog
                (LineID, CUSID, CUSNAME, Role, Content,
                 ToolName, ToolArgsJson, ToolResultJson,
                 TaskID, LineMessageID)
            OUTPUT INSERTED.MessageID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                line_id,
                cusid,
                cusname,
                role,
                content,
                tool_name,
                _dumps(tool_args),
                _dumps(tool_result),
                task_id,
                line_message_id,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def insert(**kwargs) -> int:
    return await run_blocking(_insert, **kwargs)


def _get_recent(line_id: str, limit: int) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT TOP ({int(limit)}) MessageID, Role, Content,
                   ToolName, ToolArgsJson, ToolResultJson, TaskID, CreatedAt
            FROM dbo.MessageLog
            WHERE LineID = ?
            ORDER BY CreatedAt DESC, MessageID DESC
            """,
            (line_id,),
        )
        rows = rows_as_dicts(cur)
        rows.reverse()
        return rows


async def get_recent(line_id: str, limit: int = 10) -> list[dict]:
    return await run_blocking(_get_recent, line_id, limit)


# ── Atomic webhook dedupe ────────────────────────────────────────────────
# Migration 005 added a filtered unique index on (LineMessageID) WHERE
# Role='user'. We rely on that constraint instead of a SELECT-then-INSERT
# (which is racy under concurrent webhook retries).

import pyodbc as _pyodbc  # local alias for the integrity-error catch


def _claim_user_message(
    *,
    line_id: str,
    cusid: str | None,
    cusname: str | None,
    content: str,
    task_id: int | None,
    line_message_id: str | None,
) -> tuple[int | None, bool]:
    """Atomically claim ownership of a LINE webhook event.

    Returns (message_id, is_duplicate).
        is_duplicate = True  → another caller already inserted this
                               LineMessageID; the orchestrator must NOT
                               dispatch any handler for this event.
        is_duplicate = False → we won the race; safe to continue.
    """
    with connect() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO dbo.MessageLog
                    (LineID, CUSID, CUSNAME, Role, Content,
                     ToolName, ToolArgsJson, ToolResultJson,
                     TaskID, LineMessageID)
                OUTPUT INSERTED.MessageID
                VALUES (?, ?, ?, 'user', ?, NULL, NULL, NULL, ?, ?)
                """,
                (line_id, cusid, cusname, content, task_id, line_message_id),
            )
            new_id = int(cur.fetchone()[0])
            conn.commit()
            return new_id, False
        except _pyodbc.IntegrityError:
            conn.rollback()
            return None, True


async def claim_user_message(**kwargs) -> tuple[int | None, bool]:
    return await run_blocking(_claim_user_message, **kwargs)


# Audit fix #2 (round 2 — 2026-05-06): the dedupe claim is now the FIRST
# action in handle_user_message, BEFORE resolving the customer or creating
# a Task. We insert the user-row with NULL cusid / cusname / task_id and
# backfill those fields once they're known. `attach_context` does the
# backfill — it does NOT change role / content / line_message_id.

def _attach_context(
    message_id: int,
    *,
    cusid: str | None,
    cusname: str | None,
    task_id: int | None,
) -> None:
    sets: list[str] = []
    params: list[object] = []
    if cusid is not None:
        sets.append("CUSID = ?"); params.append(cusid)
    if cusname is not None:
        sets.append("CUSNAME = ?"); params.append(cusname)
    if task_id is not None:
        sets.append("TaskID = ?"); params.append(task_id)
    if not sets:
        return
    params.append(message_id)
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"UPDATE dbo.MessageLog SET {', '.join(sets)} WHERE MessageID = ?",
            params,
        )
        conn.commit()


async def attach_context(message_id: int, **kwargs) -> None:
    return await run_blocking(_attach_context, message_id, **kwargs)
