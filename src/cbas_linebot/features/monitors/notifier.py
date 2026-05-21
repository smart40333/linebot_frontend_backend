"""Teams / Power Automate notification helper for operational monitors.

Webhook URLs are read from `.env` via settings only. Do not hardcode or log them.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from cbas_linebot.core.config import settings


@dataclass
class NotifyResult:
    ok: bool
    status_code: int | None = None
    error: str = ""
    dry_run: bool = False
    configured: bool = False
    skipped: bool = False


def _url_for(channel: str) -> str:
    code = (channel or "").strip()
    if code == "133008":
        return settings.teams_133008_url or settings.teams_relay_url
    if code == "105070":
        return settings.teams_105070_url or settings.teams_relay_url
    return settings.teams_relay_url


def _has_valid_monitor_items(payload: dict) -> bool:
    """Return True only when payload has at least one non-empty monitor stock code."""
    if not isinstance(payload, dict):
        return False
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        return False
    for item in items:
        if isinstance(item, dict) and str(item.get("StockCode") or "").strip():
            return True
    return False


def send_power_automate(channel: str, payload: dict, dry_run: bool = False) -> NotifyResult:
    """POST JSON to the configured Power Automate URL.

    Returns a structured result and never exposes the URL in messages/logs.
    """
    url = _url_for(channel)
    code = (channel or "").strip()
    if code in {"105070", "133008"} and not _has_valid_monitor_items(payload):
        return NotifyResult(
            ok=False,
            dry_run=dry_run,
            configured=bool(url),
            skipped=True,
            error=f"no detected rows for {code}; Teams notification skipped",
        )
    if dry_run:
        return NotifyResult(ok=True, dry_run=True, configured=bool(url))
    if not url:
        return NotifyResult(ok=False, configured=False, error=f"Teams/Power Automate URL for {channel} is not configured")

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = int(getattr(resp, "status", 0) or 0)
            return NotifyResult(ok=status in (200, 201, 202), status_code=status, configured=True)
    except urllib.error.HTTPError as exc:
        detail = exc.read(300).decode("utf-8", errors="replace") if exc.fp else ""
        return NotifyResult(ok=False, status_code=exc.code, configured=True, error=detail or str(exc))
    except Exception as exc:  # pragma: no cover - network environment dependent
        return NotifyResult(ok=False, configured=True, error=str(exc))
