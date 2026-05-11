"""Teams relay (Power Automate webhook).

`relay()` returns (ok, response). It only returns ok=True when the message was
*actually* delivered to Power Automate — an unset / unreachable URL counts as
failure so callers (e.g. settlement handler) won't tell the customer the
question was relayed when it wasn't.
"""

from __future__ import annotations

import json

import httpx

from cbas_linebot.core.config import settings
from cbas_linebot.core.logging import get_logger

log = get_logger(__name__)

_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=15.0)
    return _client


async def relay(payload: dict) -> tuple[bool, str]:
    """POST payload to Power Automate. Returns (ok, response_text).

    ok=True   — Power Automate accepted the request (HTTP 2xx).
    ok=False  — URL not configured, network error, timeout, or non-2xx.
    Callers must treat ok=False as "not yet relayed".
    """
    if not settings.teams_relay_url:
        log.warning(
            "teams_relay: TEAMS_RELAY_URL not configured; payload not sent. payload=%s",
            json.dumps(payload, ensure_ascii=False),
        )
        return False, "no_url_configured"
    try:
        resp = await get_client().post(
            settings.teams_relay_url,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
        resp.raise_for_status()
        return True, resp.text
    except Exception as exc:
        log.warning("teams_relay failed: %s", exc)
        return False, str(exc)
