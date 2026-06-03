from __future__ import annotations

"""Read-only daily context extractor for CBAS LineBot LLM response review.

This script is intentionally read-only: it queries today's MessageLog/LLMRun and
runs the existing read-only daily monitor. It prints JSON for the Hermes 16:30
LLM review job.
"""

import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts  # noqa: E402
import linebot_readonly_monitor as monitor  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def _json_default(value: Any) -> str:
    return str(value)


def _safe_query(sql: str, params: tuple = ()) -> dict[str, Any]:
    try:
        with connect() as conn:
            cur = conn.cursor()
            cur.execute(sql, params)
            return {"ok": True, "rows": rows_as_dicts(cur), "error": None}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "rows": [], "error": f"{type(exc).__name__}: {exc}"}


def _mask(value: Any) -> str:
    s = "" if value is None else str(value)
    s = re.sub(r"\bU[0-9a-fA-F]{20,}\b", "U[REDACTED]", s)
    s = re.sub(r"[A-Za-z0-9_\-]{32,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}", "[REDACTED_JWT]", s)
    return s


def _clip(value: Any, limit: int = 1000) -> str:
    s = _mask(value).replace("\r", " ").strip()
    if len(s) > limit:
        return s[:limit] + "...[TRUNCATED]"
    return s


def _clean_message_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "MessageID": row.get("MessageID"),
        "CreatedAt": _json_default(row.get("CreatedAt")),
        "CUSID": _mask(row.get("CUSID")),
        "CUSNAME": _mask(row.get("CUSNAME")),
        "Role": row.get("Role"),
        "Content": _clip(row.get("Content"), 1200),
        "ToolName": row.get("ToolName"),
        "TaskID": row.get("TaskID"),
        "LineMessageID": _mask(row.get("LineMessageID")),
    }


def _clean_llm_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "RunID": row.get("RunID"),
        "CreatedAt": _json_default(row.get("CreatedAt")),
        "Purpose": row.get("Purpose"),
        "CUSID": _mask(row.get("CUSID")),
        "TaskID": row.get("TaskID"),
        "Model": row.get("Model"),
        "PromptVersion": row.get("PromptVersion"),
        "OutputJson": _clip(row.get("OutputJson"), 1600),
        "Error": _clip(row.get("Error"), 800),
    }


def _build_turns(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    turns: list[dict[str, Any]] = []
    by_key: dict[tuple[Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for m in messages:
        key = (m.get("TaskID"), m.get("CUSID") or m.get("LineMessageID"))
        by_key[key].append(m)

    for key, rows in by_key.items():
        rows = sorted(rows, key=lambda r: (str(r.get("CreatedAt")), int(r.get("MessageID") or 0)))
        for i, row in enumerate(rows):
            if str(row.get("Role") or "").lower() != "user":
                continue
            following = []
            for nxt in rows[i + 1 : i + 5]:
                role = str(nxt.get("Role") or "").lower()
                if role == "user":
                    break
                if role in {"assistant", "system"} or nxt.get("ToolName"):
                    following.append(nxt)
            turns.append({
                "key": str(key),
                "user": _clean_message_row(row),
                "responses_after_user": [_clean_message_row(x) for x in following],
            })
    return turns[-80:]


def main() -> int:
    today_messages = _safe_query(
        """
        SELECT TOP 250 MessageID, CreatedAt, CUSID, CUSNAME, Role, Content,
               ToolName, TaskID, LineMessageID
        FROM dbo.MessageLog
        WHERE CreatedAt >= CAST(GETDATE() AS DATE)
        ORDER BY CreatedAt ASC, MessageID ASC
        """
    )
    today_llm = _safe_query(
        """
        SELECT TOP 150 RunID, CreatedAt, Purpose, CUSID, TaskID, Model,
               PromptVersion, OutputJson, Error
        FROM dbo.LLMRun
        WHERE CreatedAt >= CAST(GETDATE() AS DATE)
        ORDER BY CreatedAt ASC, RunID ASC
        """
    )
    today_tasks = _safe_query(
        """
        SELECT TOP 100 TaskID, LineID, CUSID, TaskType, Status, Summary, StateJson,
               LastUserText, LastBotText, CreatedAt, UpdatedAt, ClosedAt
        FROM dbo.Task
        WHERE CreatedAt >= CAST(GETDATE() AS DATE) OR UpdatedAt >= CAST(GETDATE() AS DATE)
        ORDER BY COALESCE(UpdatedAt, CreatedAt) DESC, TaskID DESC
        """
    )
    today_orders = _safe_query(
        """
        SELECT TOP 80 OrderLogID, TaskID, CUSID, CUSNAME, SecurityCode, SecurityName,
               BS, Quantity, Price, Serial, Status, CsvPath, Error, SourceMessage, CreatedAt
        FROM dbo.OrderLog
        WHERE CreatedAt >= CAST(GETDATE() AS DATE)
        ORDER BY CreatedAt DESC, OrderLogID DESC
        """
    )
    today_quota = _safe_query(
        """
        SELECT TOP 80 ID, [Date], CUSID, Name, Underlying, UnderlyingName,
               HowMany, Chat, Replied, ProvidedQty, Comment
        FROM dbo.Quota_Asking
        WHERE [Date] >= CAST(GETDATE() AS DATE)
        ORDER BY [Date] DESC, ID DESC
        """
    )

    messages = today_messages["rows"] if today_messages["ok"] else []
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "read_only": True,
        "auto_fix": False,
        "auto_restart": False,
        "purpose": "daily_llm_response_accuracy_review_context",
        "daily_monitor": monitor.daily_report(),
        "query_status": {
            "messages": {"ok": today_messages["ok"], "count": len(today_messages["rows"]), "error": today_messages["error"]},
            "llm_runs": {"ok": today_llm["ok"], "count": len(today_llm["rows"]), "error": today_llm["error"]},
            "tasks": {"ok": today_tasks["ok"], "count": len(today_tasks["rows"]), "error": today_tasks["error"]},
            "orders": {"ok": today_orders["ok"], "count": len(today_orders["rows"]), "error": today_orders["error"]},
            "quota": {"ok": today_quota["ok"], "count": len(today_quota["rows"]), "error": today_quota["error"]},
        },
        "conversation_turns_for_review": _build_turns(messages),
        "llm_runs_for_review": [_clean_llm_row(r) for r in today_llm["rows"][-100:]],
        "tasks_for_context": [
            {k: _clip(v, 1200) if k in {"StateJson", "LastBotText"} else _mask(v) for k, v in r.items()}
            for r in today_tasks["rows"][:80]
        ],
        "orders_for_context": [
            {k: _clip(v, 800) if k in {"CsvPath", "Error"} else _mask(v) for k, v in r.items()}
            for r in today_orders["rows"][:80]
        ],
        "quota_for_context": [
            {k: _clip(v, 800) if k in {"Chat", "Comment"} else _mask(v) for k, v in r.items()}
            for r in today_quota["rows"][:80]
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
