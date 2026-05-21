"""Fire-and-forget client used by the bot to ping the admin dashboard.

If the admin server is not running we silently swallow the error — the bot
keeps working; the dashboard just misses live updates until next poll.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from cbas_linebot.core.config import settings
from cbas_linebot.core.logging import get_logger

log = get_logger(__name__)

_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=2.0)
    return _client


def _admin_base() -> str:
    return getattr(settings, "admin_url", f"http://127.0.0.1:{settings.admin_port}")


async def _post(path: str, payload: dict[str, Any]) -> None:
    try:
        await _get_client().post(_admin_base() + path, json=payload)
    except Exception as exc:
        log.debug("admin notify %s failed: %s", path, exc)


def fire(path: str, payload: dict[str, Any]) -> None:
    """Schedule a non-blocking notify POST. Safe to call without await."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(_post(path, payload))


def notify_unbound(line_id: str, display_name: str = "") -> None:
    fire("/internal/notify/unbound", {"line_id": line_id, "display_name": display_name})


def drop_unbound(line_id: str) -> None:
    """Remove a LineID from the Admin dashboard unbound queue."""
    fire("/internal/notify/unbound/drop", {"line_id": line_id})


def notify_pending(summary: str = "") -> None:
    fire("/internal/notify/pending", {"summary": summary})


def notify_quota(summary: str = "") -> None:
    fire("/internal/notify/quota", {"summary": summary})


def notify_feed(event: str, summary: str) -> None:
    fire("/internal/notify/feed", {"event": event, "summary": summary})
