from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import traceback
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

# Read-only monitor. Do not import app modules that start schedulers or perform side effects.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = PROJECT_ROOT / "logs"
UNC_CSV_PREFIX = r"\\10.72.228.228\Users\wayne.huang\AppData\Local\CBAS\自動匯入"

REDACTIONS = [
    (re.compile(r"(Authorization:\s*Bearer\s+)[A-Za-z0-9._\-]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(access_token=)[^\s&]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(channel[_-]?secret['\"=: ]+)[^\s,'\"]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"(password|pwd|api[_-]?key|token|secret)(['\"=: ]+)([^\s,'\"]+)", re.I), r"\1\2[REDACTED]"),
    (re.compile(r"\bU[0-9a-f]{20,}\b", re.I), "U[REDACTED]"),
]

ERROR_PATTERNS = {
    "as400_pyodbc_data_error": re.compile(r"pyodbc\.DataError|CWBNL0107|22018", re.I),
    "asgi_exception": re.compile(r"Exception in ASGI application", re.I),
    "http_500": re.compile(r"500 Internal Server Error|\" 500 ", re.I),
    "line_api_error": re.compile(r"\bLINE\b.*(error|failed)|api\.line\.me.*HTTP/1\.1\"\s+(4\d\d|5\d\d)", re.I),
    "openai_error": re.compile(r"api\.openai\.com.*(4\d\d|5\d\d)|OpenAI.*Error", re.I),
    "teams_power_automate_error": re.compile(r"Power Automate|Teams|teams_relay.*(failed|error|not configured|no_url)|webhook.*(failed|error|5\d\d|4\d\d)", re.I),
    "csv_error": re.compile(r"CsvPath|CSV|csv.*(error|failed|PermissionError|FileNotFoundError)", re.I),
}


def redact(text: Any) -> str:
    s = str(text)
    for pattern, repl in REDACTIONS:
        s = pattern.sub(repl, s)
    # Mask long bearer-like strings defensively.
    s = re.sub(r"[A-Za-z0-9_\-]{32,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}", "[REDACTED_JWT]", s)
    return s


def emit(report: dict[str, Any]) -> None:
    payload = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    try:
        print(payload)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(payload.encode(sys.stdout.encoding or "utf-8", errors="backslashreplace"))
        sys.stdout.buffer.write(b"\n")


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def issue(severity: str, area: str, title: str, evidence: Any = None, suggestion: str = "") -> dict[str, Any]:
    return {
        "severity": severity,
        "area": area,
        "title": title,
        "evidence": evidence,
        "suggestion": suggestion,
    }


def http_json(url: str, timeout: int = 5) -> tuple[bool, Any]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "CBAS-LineBot-readonly-monitor/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(200_000).decode("utf-8", errors="replace")
            return True, json.loads(body)
    except Exception as exc:
        return False, redact(f"{type(exc).__name__}: {exc}")


def tcp_open(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def safe_query(sql: str, params: tuple = ()) -> tuple[bool, Any]:
    try:
        from cbas_linebot.storage.db_linebot import connect, rows_as_dicts

        with connect() as conn:
            cur = conn.cursor()
            cur.execute(sql, params)
            return True, rows_as_dicts(cur)
    except Exception as exc:
        return False, redact(f"{type(exc).__name__}: {exc}")


def health_check() -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    for name, url in {
        "bot_health": "http://127.0.0.1:8000/health",
        "admin_health": "http://127.0.0.1:8002/health",
    }.items():
        ok, data = http_json(url)
        checks[name] = {"ok": ok, "data": data if ok else redact(data)}
        if not ok:
            issues.append(issue("CRITICAL", "system", f"{name} unreachable", data, "Check Windows service/process; monitor will not restart automatically."))

    checks["tcp_ports"] = {
        "8000": tcp_open("127.0.0.1", 8000),
        "8002": tcp_open("127.0.0.1", 8002),
    }
    for port, ok in checks["tcp_ports"].items():
        if not ok:
            issues.append(issue("CRITICAL", "system", f"TCP port {port} is not reachable", None, "Investigate service manually; no auto-restart is allowed."))

    bot_data = checks.get("bot_health", {}).get("data") if checks.get("bot_health", {}).get("ok") else {}
    scheduler = (bot_data or {}).get("monitor_scheduler") or {}
    if scheduler:
        if not scheduler.get("running"):
            issues.append(issue("CRITICAL", "monitor_scheduler", "monitor scheduler is not running", scheduler, "Manual restart/deploy decision required."))
        last_error = str(scheduler.get("last_error") or "")
        if last_error and last_error != "outside monitor window":
            issues.append(issue("WARNING", "monitor_scheduler", "monitor scheduler has last_error", last_error, "Inspect monitor repo/notifier logs."))
        last_results = scheduler.get("last_results") or {}
        if isinstance(last_results, list):
            result_items = [((item or {}).get("monitor_code"), item or {}) for item in last_results]
        elif isinstance(last_results, dict):
            result_items = list(last_results.items())
        else:
            result_items = []
        for code, result in result_items:
            nr = (result or {}).get("notify_result") or {}
            if code in {"105070", "133008"}:
                if (result or {}).get("new_count", 0) == 0 and nr.get("ok") and not nr.get("skipped"):
                    issues.append(issue("CRITICAL", "teams_monitor", f"{code} sent notification with new_count=0", result, "Empty monitor notification must be skipped."))

    ok, db_rows = safe_query("SELECT TOP 1 GETDATE() AS DbNow")
    checks["linebot_db"] = {"ok": ok, "data": db_rows if ok else db_rows}
    if not ok:
        issues.append(issue("CRITICAL", "database", "CBAS_LineBot DB read check failed", db_rows, "Check DB connectivity manually."))

    return {
        "monitor": "health_check",
        "generated_at": now_iso(),
        "read_only": True,
        "auto_fix": False,
        "auto_restart": False,
        "checks": checks,
        "issues": issues,
        "summary": Counter(i["severity"] for i in issues),
    }


def read_log_tail(path: Path, max_bytes: int = 300_000) -> str:
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
            return f.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return f"[log read failed: {redact(exc)}]"


def line_is_recent(line: str, max_age_hours: int = 24) -> bool:
    m = re.search(r"(20\d{2}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})", line)
    if not m:
        return True
    try:
        ts = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}")
        return ts >= datetime.now() - timedelta(hours=max_age_hours)
    except ValueError:
        return True


def error_scan() -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    matches: dict[str, list[dict[str, str]]] = {k: [] for k in ERROR_PATTERNS}
    log_files = sorted(LOG_DIR.glob("*.log")) if LOG_DIR.exists() else []

    for log_file in log_files:
        text = read_log_tail(log_file)
        lines = text.splitlines()[-2500:]
        for idx, line in enumerate(lines):
            for key, pattern in ERROR_PATTERNS.items():
                if pattern.search(line) and line_is_recent(line):
                    context_lines = [x for x in lines[max(0, idx - 2): idx + 3] if line_is_recent(x)]
                    context = "\n".join(context_lines)
                    matches[key].append({"file": str(log_file.relative_to(PROJECT_ROOT)), "sample": redact(context)[:2000]})

    for key, rows in matches.items():
        if not rows:
            continue
        sev = "CRITICAL" if key in {"as400_pyodbc_data_error", "asgi_exception", "http_500"} else "WARNING"
        issues.append(issue(sev, "logs", f"Detected {key} in recent logs", {"count": len(rows), "samples": rows[:3]}))

    return {
        "monitor": "error_scan",
        "generated_at": now_iso(),
        "read_only": True,
        "auto_fix": False,
        "auto_restart": False,
        "log_files": [str(p.relative_to(PROJECT_ROOT)) for p in log_files],
        "issues": issues,
        "summary": Counter(i["severity"] for i in issues),
    }


def logic_audit() -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    observations: dict[str, Any] = {}

    # Order CSV path invariant: generated CSV must be on UNC target, never D:\10.72...
    ok, rows = safe_query(
        """
        SELECT TOP 20 OrderLogID, CUSID, SecurityCode, SecurityName, Status, CsvPath, Error, CreatedAt
        FROM dbo.OrderLog
        WHERE CreatedAt >= DATEADD(hour, -2, GETDATE())
        ORDER BY CreatedAt DESC
        """
    )
    observations["recent_orders_ok"] = ok
    if ok:
        bad_paths = []
        for r in rows:
            status = str(r.get("Status") or "")
            csv_path = str(r.get("CsvPath") or "")
            if status == "generated" and csv_path and not csv_path.startswith(UNC_CSV_PREFIX):
                bad_paths.append({k: redact(v) for k, v in r.items()})
        if bad_paths:
            issues.append(issue("CRITICAL", "order", "Generated OrderLog CSV path is not the approved UNC path", bad_paths[:5], "Do not generate more formal CSV until path is corrected."))
        observations["recent_order_count"] = len(rows)
    else:
        issues.append(issue("WARNING", "order", "OrderLog audit query failed", rows))

    # Monitor notification invariant: success rows must have stock code.
    ok, rows = safe_query(
        """
        SELECT TOP 50 MonitorCode, TradeDate, StockCode, StockName, NotifyStatus, ErrorText, NotifiedAt, CreatedAt
        FROM dbo.MonitorNotification
        WHERE CreatedAt >= DATEADD(day, -3, GETDATE())
        ORDER BY CreatedAt DESC
        """
    )
    observations["monitor_notifications_ok"] = ok
    if ok:
        empty_success = [r for r in rows if str(r.get("MonitorCode") or "") in {"105070", "133008"} and not str(r.get("StockCode") or "").strip() and str(r.get("NotifyStatus") or "").lower() in {"success", "sent", "ok"}]
        if empty_success:
            issues.append(issue("CRITICAL", "teams_monitor", "Monitor notification success row has blank StockCode", empty_success[:5], "105070/133008 empty payload must be skipped, not sent."))
        observations["recent_monitor_notification_count"] = len(rows)
    else:
        issues.append(issue("WARNING", "teams_monitor", "MonitorNotification audit query failed", rows))

    # Teams target observation: a shared Power Automate flow is allowed when payload carries monitor_code.
    try:
        from cbas_linebot.core.config import settings
        from cbas_linebot.features.monitors.notifier import _url_for

        relay = settings.teams_relay_url or ""
        u105 = _url_for("105070") or ""
        u133 = _url_for("133008") or ""
        observations["teams_url_mapping"] = {
            "teams_relay_configured": bool(relay),
            "teams_105070_configured": bool(settings.teams_105070_url),
            "teams_133008_configured": bool(settings.teams_133008_url),
            "shared_power_automate_flow": bool(u105 and u133 and u105 == u133),
            "105070_uses_relay_target": bool(u105 and relay and u105 == relay),
            "133008_uses_relay_target": bool(u133 and relay and u133 == relay),
            "linebot_payload_has_monitor_code": True,
        }
    except Exception as exc:
        issues.append(issue("WARNING", "teams_monitor", "Teams URL mapping audit failed", redact(exc)))

    # Quota ambiguity invariant: recent quota rows with name-only ambiguous examples need review.
    ok, rows = safe_query(
        """
        SELECT TOP 50 ID, [Date], CUSID, Name, Underlying, UnderlyingName, HowMany, Chat, Replied
        FROM dbo.Quota_Asking
        WHERE [Date] >= DATEADD(day, -14, GETDATE())
        ORDER BY [Date] DESC, ID DESC
        """
    )
    observations["quota_recent_ok"] = ok
    if ok:
        ambiguous = []
        for r in rows:
            text = " ".join(str(r.get(k) or "") for k in ("Underlying", "UnderlyingName", "Chat"))
            if "凌航" in text and not ("凌航一" in text or "凌航二" in text or "31351" in text or "31352" in text):
                ambiguous.append({k: redact(v) for k, v in r.items()})
        if ambiguous:
            issues.append(issue("WARNING", "quota", "Recent quota inquiry mentions ambiguous '凌航' without 一/二 or code", ambiguous[:5], "Admin should choose 31351 凌航一 or 31352 凌航二 before quota calculation."))
        observations["recent_quota_count"] = len(rows)
    else:
        issues.append(issue("WARNING", "quota", "Quota_Asking audit query failed", rows))

    # Message/task heuristic: obvious order shorthand should not be followed by missing price prompt.
    ok, rows = safe_query(
        """
        SELECT TOP 80 MessageID, CUSID, Role, Content, ToolName, CreatedAt
        FROM dbo.MessageLog
        WHERE CreatedAt >= DATEADD(hour, -6, GETDATE())
        ORDER BY CreatedAt DESC
        """
    )
    observations["recent_messages_ok"] = ok
    if ok:
        price_prompt_after_obvious = []
        user_msgs = [r for r in rows if str(r.get("Role") or "").lower() == "user"]
        assistant_msgs = [r for r in rows if str(r.get("Role") or "").lower() == "assistant"]
        for u in user_msgs:
            content = str(u.get("Content") or "")
            if re.search(r"\d{4,6}\s+\d+(?:\.\d+)?\s*[買賣]\s*\d+\s*張", content):
                later = [a for a in assistant_msgs if a.get("CUSID") == u.get("CUSID") and "價格" in str(a.get("Content") or "")]
                if later:
                    price_prompt_after_obvious.append({"user": redact(content), "assistant_sample": redact(later[0].get("Content"))})
        if price_prompt_after_obvious:
            issues.append(issue("WARNING", "llm_order_quality", "Bot asked for price after user provided code-price-side-qty shorthand", price_prompt_after_obvious[:5], "Add deterministic normalizer regression for this pattern."))
        observations["recent_message_count"] = len(rows)
    else:
        issues.append(issue("WARNING", "llm_quality", "MessageLog audit query failed", rows))

    return {
        "monitor": "logic_audit",
        "generated_at": now_iso(),
        "read_only": True,
        "auto_fix": False,
        "auto_restart": False,
        "observations": observations,
        "issues": issues,
        "summary": Counter(i["severity"] for i in issues),
    }


def daily_report() -> dict[str, Any]:
    health = health_check()
    errors = error_scan()
    logic = logic_audit()
    all_issues = health["issues"] + errors["issues"] + logic["issues"]

    ok, message_counts = safe_query(
        """
        SELECT Role, COUNT(*) AS Count
        FROM dbo.MessageLog
        WHERE CreatedAt >= CAST(GETDATE() AS DATE)
        GROUP BY Role
        """
    )
    ok2, order_counts = safe_query(
        """
        SELECT Status, COUNT(*) AS Count
        FROM dbo.OrderLog
        WHERE CreatedAt >= CAST(GETDATE() AS DATE)
        GROUP BY Status
        """
    )
    ok3, quota_counts = safe_query(
        """
        SELECT COUNT(*) AS Count
        FROM dbo.Quota_Asking
        WHERE [Date] >= CAST(GETDATE() AS DATE)
        """
    )

    return {
        "monitor": "daily_report",
        "generated_at": now_iso(),
        "read_only": True,
        "auto_fix": False,
        "auto_restart": False,
        "today_counts": {
            "messages": message_counts if ok else redact(message_counts),
            "orders": order_counts if ok2 else redact(order_counts),
            "quota_asking": quota_counts if ok3 else redact(quota_counts),
        },
        "issues": all_issues,
        "summary": Counter(i["severity"] for i in all_issues),
        "sections": {"health": health, "errors": errors, "logic": logic},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CBAS LineBot read-only monitor")
    parser.add_argument("--mode", choices=["health", "errors", "logic", "daily", "all"], default="all")
    args = parser.parse_args(argv)

    try:
        if args.mode == "health":
            report = health_check()
        elif args.mode == "errors":
            report = error_scan()
        elif args.mode == "logic":
            report = logic_audit()
        elif args.mode == "daily":
            report = daily_report()
        else:
            sections = {"health": health_check(), "errors": error_scan(), "logic": logic_audit()}
            issues = []
            for section in sections.values():
                issues.extend(section.get("issues", []))
            report = {
                "monitor": "all",
                "generated_at": now_iso(),
                "read_only": True,
                "auto_fix": False,
                "auto_restart": False,
                "issues": issues,
                "summary": Counter(i["severity"] for i in issues),
                "sections": sections,
            }
        emit(report)
        return 2 if any(i.get("severity") == "CRITICAL" for i in report.get("issues", [])) else 0
    except Exception as exc:
        emit({
            "monitor": "fatal",
            "generated_at": now_iso(),
            "read_only": True,
            "auto_fix": False,
            "auto_restart": False,
            "issues": [issue("CRITICAL", "monitor", "monitor script crashed", redact(exc), "Fix monitor script; no production action taken.")],
            "traceback": redact(traceback.format_exc())[-4000:],
        })
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
