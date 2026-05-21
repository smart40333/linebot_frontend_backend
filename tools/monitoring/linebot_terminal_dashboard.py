from __future__ import annotations

import argparse
import os
import sys
import time
from collections import Counter
from datetime import datetime
from typing import Any

from linebot_readonly_monitor import daily_report, error_scan, health_check, logic_audit


BANNER = "CBAS LineBot Read-Only Monitor Dashboard"


def severity_counts(issues: list[dict[str, Any]]) -> str:
    if not issues:
        return "OK"
    counts = Counter(str(i.get("severity") or "UNKNOWN") for i in issues)
    order = ["CRITICAL", "WARNING", "INFO", "UNKNOWN"]
    return " / ".join(f"{k}:{counts[k]}" for k in order if counts.get(k))


def line(label: str, value: Any) -> str:
    return f"{label:<26} {value}"


def compact_issue(issue: dict[str, Any]) -> str:
    sev = issue.get("severity", "UNKNOWN")
    area = issue.get("area", "unknown")
    title = issue.get("title", "")
    suggestion = issue.get("suggestion") or ""
    if suggestion:
        return f"[{sev}] {area}: {title} | 建議: {suggestion}"
    return f"[{sev}] {area}: {title}"


def render_health(report: dict[str, Any]) -> list[str]:
    checks = report.get("checks") or {}
    bot = checks.get("bot_health") or {}
    admin = checks.get("admin_health") or {}
    ports = checks.get("tcp_ports") or {}
    db = checks.get("linebot_db") or {}
    bot_data = bot.get("data") if bot.get("ok") else {}
    scheduler = (bot_data or {}).get("monitor_scheduler") or {}
    return [
        line("Bot health", "OK" if bot.get("ok") else "FAIL"),
        line("Admin health", "OK" if admin.get("ok") else "FAIL"),
        line("Port 8000", "OPEN" if ports.get("8000") else "CLOSED"),
        line("Port 8002", "OPEN" if ports.get("8002") else "CLOSED"),
        line("DB read", "OK" if db.get("ok") else "FAIL"),
        line("Scheduler running", scheduler.get("running", "n/a")),
        line("Scheduler last tick", scheduler.get("last_tick_at", "n/a")),
        line("Scheduler last error", scheduler.get("last_error", "")),
        line("Health issues", severity_counts(report.get("issues") or [])),
    ]


def render_logic(report: dict[str, Any]) -> list[str]:
    obs = report.get("observations") or {}
    return [
        line("Recent orders", obs.get("recent_order_count", "n/a")),
        line("Monitor notifications", obs.get("recent_monitor_notification_count", "n/a")),
        line("Quota rows", obs.get("recent_quota_count", "n/a")),
        line("Message rows", obs.get("recent_message_count", "n/a")),
        line("Logic issues", severity_counts(report.get("issues") or [])),
    ]


def render_daily(report: dict[str, Any]) -> list[str]:
    counts = report.get("today_counts") or {}
    out = [line("Daily issues", severity_counts(report.get("issues") or []))]
    for section in ("messages", "orders", "quota_asking"):
        rows = counts.get(section)
        out.append(line(f"Today {section}", rows if rows is not None else "n/a"))
    return out


def render(mode: str) -> str:
    health = health_check()
    errors = error_scan()
    logic = logic_audit()
    daily = daily_report() if mode == "full" else None

    lines: list[str] = []
    lines.append("=" * 78)
    lines.append(BANNER)
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("Mode: READ-ONLY | no restart | no kill | no DB write | no Teams/LINE push | no CSV")
    lines.append("=" * 78)
    lines.append("")

    lines.append("[HEALTH]")
    lines.extend(render_health(health))
    lines.append("")

    lines.append("[ERROR SCAN]")
    lines.append(line("Error issues", severity_counts(errors.get("issues") or [])))
    lines.append(line("Log files", ", ".join(errors.get("log_files") or [])))
    lines.append("")

    lines.append("[LOGIC AUDIT]")
    lines.extend(render_logic(logic))
    lines.append("")

    if daily:
        lines.append("[DAILY COUNTS]")
        lines.extend(render_daily(daily))
        lines.append("")

    all_issues = (health.get("issues") or []) + (errors.get("issues") or []) + (logic.get("issues") or [])
    if daily:
        # Avoid repeating nested daily section issues; dashboard issue list uses direct health/errors/logic output.
        pass
    lines.append("[ISSUES]")
    if not all_issues:
        lines.append("OK: health/errors/logic no issues detected.")
    else:
        for item in all_issues[:20]:
            lines.append(compact_issue(item))
        if len(all_issues) > 20:
            lines.append(f"... and {len(all_issues) - 20} more issues")
    lines.append("")
    lines.append("Use Ctrl+C to exit watch mode. This dashboard never modifies production state.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only terminal dashboard for CBAS LineBot monitoring")
    parser.add_argument("--once", action="store_true", help="Render once and exit")
    parser.add_argument("--interval", type=int, default=60, help="Refresh interval seconds in watch mode")
    parser.add_argument("--mode", choices=["compact", "full"], default="compact", help="full includes daily count query")
    args = parser.parse_args(argv)

    if args.once:
        print(render(args.mode))
        return 0

    while True:
        os.system("cls" if os.name == "nt" else "clear")
        print(render(args.mode))
        sys.stdout.flush()
        time.sleep(max(5, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
