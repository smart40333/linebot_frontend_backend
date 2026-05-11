"""End-to-end dry run of the orchestrator without touching LINE.

Monkey-patches line_client.push_text so the bot's outbound messages print to
stdout instead of going to LINE. Uses a real bound LineID so the classifier
sees `bound=true`. Each scenario invokes `orchestrator.handle_user_message`
which classifies the text into one of the seven intents and runs the
matching handler.

Scenarios run:
  1. Order intent       — "買36913 8張 122.65"
  2. Order slot fill    — "買 36913 8張"  (no price → handler asks for it)
  3. Quota intent       — "我想知道 36913 還能買幾張"
  4. Settlement intent  — "我明天要繳多少交割款"
  5. system_help intent — "中台的下單按鈕沒有跑出來怎麼辦"
"""

from __future__ import annotations

import asyncio
import sys

import pyodbc

PROJECT_ROOT = sys.path[0]
sys.path.insert(0, "src")

from cbas_linebot.agent import orchestrator  # noqa: E402
from cbas_linebot.core.config import settings  # noqa: E402
from cbas_linebot.integrations import line_client  # noqa: E402

OUTBOUND: list[tuple[str, str]] = []


async def fake_push_text(user_id: str, text: str) -> None:
    OUTBOUND.append((user_id, text))
    print(f"  [LINE push -> {user_id[:10]}...] {text}")


line_client.push_text = fake_push_text  # type: ignore[assignment]


def _pick_test_line_id() -> tuple[str, str, str]:
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    cur = conn.cursor()
    cur.execute(
        "SELECT TOP 1 CUSID, CUSNAME, LineID FROM dbo.LineID "
        "WHERE LineID IS NOT NULL AND LineID <> '' AND CUSID IS NOT NULL"
    )
    row = cur.fetchone()
    conn.close()
    return row[0], row[1], row[2]


def _close_open_tasks(line_id: str) -> None:
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    cur = conn.cursor()
    cur.execute(
        "UPDATE dbo.Task SET Status='cancelled', ClosedAt=GETDATE() "
        "WHERE LineID = ? AND Status IN ('active','waiting_user')",
        (line_id,),
    )
    conn.commit()
    conn.close()


def _dump_task_trace(line_id: str) -> None:
    conn = pyodbc.connect(**settings.linebot_db_conn_kwargs)
    cur = conn.cursor()
    cur.execute(
        "SELECT TOP 1 TaskID, TaskType, Status, Summary, StateJson "
        "FROM dbo.Task WHERE LineID = ? ORDER BY UpdatedAt DESC, TaskID DESC",
        (line_id,),
    )
    t = cur.fetchone()
    if t:
        print(f"  Task: id={t[0]} type={t[1]} status={t[2]} summary={t[3]!r}")
        print(f"        state={t[4]}")
        cur.execute(
            "SELECT ToolName, Ok, LatencyMs FROM dbo.ToolCallLog "
            "WHERE TaskID = ? ORDER BY CreatedAt",
            (t[0],),
        )
        for r in cur.fetchall():
            print(f"        tool: {r[0]:<24s} ok={r[1]} {r[2]}ms")
    conn.close()


async def run_scenario(line_id: str, label: str, messages: list[str]) -> None:
    print(f"\n========== {label} ==========")
    _close_open_tasks(line_id)
    OUTBOUND.clear()
    for i, m in enumerate(messages, 1):
        print(f"[turn {i}] user: {m}")
        await orchestrator.handle_user_message(line_id=line_id, text=m)
    _dump_task_trace(line_id)


async def main() -> None:
    cusid, cusname, line_id = _pick_test_line_id()
    print(f"Using test customer: CUSID={cusid} NAME={cusname} LINE={line_id[:12]}...")

    await run_scenario(line_id, "1. Order all-in-one",
                       ["買36913 8張 122.65"])
    await run_scenario(line_id, "2. Order multi-turn",
                       ["買 36913 8張", "122.65"])
    await run_scenario(line_id, "3. Credit inquiry",
                       ["我想知道 36913 還能買幾張，大概想買 5 張"])
    await run_scenario(line_id, "4. Settlement",
                       ["我明天要繳多少交割款"])
    await run_scenario(line_id, "5. Generic operational question",
                       ["中台的下單按鈕沒有跑出來怎麼辦"])

    print("\nDry run complete.")


if __name__ == "__main__":
    asyncio.run(main())
