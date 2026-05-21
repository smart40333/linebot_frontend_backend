"""Task repository.

Audit fix #4 (2026-05-06 follow-up): the Task state machine has a strict
in-progress / terminal split.

  In-progress (ClosedAt MUST be NULL):
      active        — newly opened, classifier picking
      waiting_user  — bot pushed a question, expecting reply

  Terminal (ClosedAt MUST be != NULL):
      done          — fully resolved
      handoff       — escalated to human
      cancelled     — customer cancelled
      failed        — system error / unrecoverable

  Helpers:
      update(task_id, status='waiting_user', ...)  → moves to in-progress,
          leaves ClosedAt NULL.
      close(task_id, status='done'|'handoff'|'cancelled'|'failed')
          → moves to terminal, sets ClosedAt = GETDATE().
          Rejects non-terminal status with ValueError.
      get_active(line_id)
          → only returns rows where ClosedAt IS NULL.
"""

from __future__ import annotations

import json
from typing import Any

from cbas_linebot.storage.db_linebot import connect, row_as_dict, run_blocking

IN_PROGRESS_STATUSES = frozenset({"active", "waiting_user"})
TERMINAL_STATUSES    = frozenset({"done", "handoff", "cancelled", "failed"})
ALLOWED_STATUSES     = IN_PROGRESS_STATUSES | TERMINAL_STATUSES


def _dumps(value: Any) -> str | None:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _get_active(line_id: str) -> dict | None:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT TOP 1 *
            FROM dbo.Task
            WHERE LineID = ?
              AND Status IN ('active', 'waiting_user')
              AND ClosedAt IS NULL
            ORDER BY UpdatedAt DESC, TaskID DESC
            """,
            (line_id,),
        )
        return row_as_dict(cur)


async def get_active(line_id: str) -> dict | None:
    return await run_blocking(_get_active, line_id)


async def get_active_state(line_id: str) -> tuple[int | None, dict]:
    """Return (task_id, parsed_state_dict) for the active task, or (None, {})."""
    row = await get_active(line_id)
    if not row:
        return None, {}
    raw = row.get("StateJson")
    if not raw:
        return int(row["TaskID"]), {}
    try:
        return int(row["TaskID"]), json.loads(raw)
    except Exception:
        return int(row["TaskID"]), {}


def _create(
    *,
    line_id: str,
    cusid: str | None,
    task_type: str,
    status: str = "active",
    summary: str = "",
    state: dict | None = None,
    last_user_text: str = "",
    last_bot_text: str = "",
) -> int:
    if status not in IN_PROGRESS_STATUSES:
        raise ValueError(
            f"create() may only open in-progress tasks; got status={status!r}"
        )
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.Task
                (LineID, CUSID, TaskType, Status, Summary, StateJson,
                 LastUserText, LastBotText)
            OUTPUT INSERTED.TaskID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                line_id, cusid, task_type, status, summary,
                _dumps(state or {}), last_user_text, last_bot_text,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def create(**kwargs) -> int:
    return await run_blocking(_create, **kwargs)


def _update(
    task_id: int,
    *,
    status: str | None = None,
    summary: str | None = None,
    state: dict | None = None,
    last_user_text: str | None = None,
    last_bot_text: str | None = None,
    task_type: str | None = None,
) -> None:
    """Update an in-progress task. Rejects terminal statuses (use close())."""
    if status is not None and status not in IN_PROGRESS_STATUSES:
        raise ValueError(
            f"update() only accepts in-progress statuses {IN_PROGRESS_STATUSES}; "
            f"use close() for terminal status {status!r}"
        )
    sets, params = [], []
    if status is not None:
        sets.append("Status = ?")
        params.append(status)
        # Defensive — should already be NULL but make it explicit.
        sets.append("ClosedAt = NULL")
    if summary is not None:
        sets.append("Summary = ?")
        params.append(summary)
    if state is not None:
        sets.append("StateJson = ?")
        params.append(_dumps(state))
    if last_user_text is not None:
        sets.append("LastUserText = ?")
        params.append(last_user_text)
    if last_bot_text is not None:
        sets.append("LastBotText = ?")
        params.append(last_bot_text)
    if task_type is not None:
        sets.append("TaskType = ?")
        params.append(task_type)
    if not sets:
        return
    sets.append("UpdatedAt = GETDATE()")
    params.append(task_id)
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"UPDATE dbo.Task SET {', '.join(sets)} WHERE TaskID = ?",
            params,
        )
        conn.commit()


async def update(task_id: int, **kwargs) -> None:
    return await run_blocking(_update, task_id, **kwargs)


def _close(task_id: int, status: str = "done") -> None:
    """Mark a task terminal — sets ClosedAt. Status MUST be a terminal one."""
    if status not in TERMINAL_STATUSES:
        raise ValueError(
            f"close() requires a terminal status {TERMINAL_STATUSES}; "
            f"got {status!r}. Use update() for waiting_user / active."
        )
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.Task
            SET Status = ?, ClosedAt = GETDATE(), UpdatedAt = GETDATE()
            WHERE TaskID = ?
            """,
            (status, task_id),
        )
        conn.commit()


async def close(task_id: int, status: str = "done") -> None:
    return await run_blocking(_close, task_id, status)


def _cleanup_stale_order_pending_states() -> int:
    """Close in-progress order pending states at the daily 14:00 boundary.

    CBAS order messages are independent trading-day events. A pending order from
    today/yesterday must not wait for a later message and accidentally merge it
    as a missing price/quantity/confirmation.
    """
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            UPDATE dbo.Task
            SET Status = 'cancelled',
                ClosedAt = GETDATE(),
                UpdatedAt = GETDATE(),
                Summary = CONCAT(
                    COALESCE(NULLIF(Summary, ''), 'order pending state'),
                    ' | auto-cancelled by daily 14:00 order pending cleanup'
                )
            WHERE Status IN ('active', 'waiting_user')
              AND ClosedAt IS NULL
              AND StateJson IS NOT NULL
              AND (
                    StateJson LIKE '%"pending_slot_fill": true%'
                 OR StateJson LIKE '%"pending_slot_fill":true%'
                 OR StateJson LIKE '%"pending_confirmation": true%'
                 OR StateJson LIKE '%"pending_confirmation":true%'
              )
            """
        )
        count = int(cur.rowcount or 0)
        conn.commit()
        return count


async def cleanup_stale_order_pending_states() -> int:
    return await run_blocking(_cleanup_stale_order_pending_states)
