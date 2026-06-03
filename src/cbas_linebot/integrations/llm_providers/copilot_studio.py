"""Copilot Studio / Power Automate LLM provider adapter.

The Power Automate HTTP trigger currently returns the Copilot answer as either:
- a JSON object,
- a raw JSON string,
- or an array containing the raw JSON string.

This module normalizes those shapes and strips occasional Markdown fences before
feature code validates the business schema.
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import httpx

from cbas_linebot.core.config import settings
from cbas_linebot.core.logging import get_logger

log = get_logger(__name__)

_RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
_MAX_RETRIES = 2
_BASE_BACKOFF = 1.0
_client: httpx.AsyncClient | None = None


def _get_client() -> httpx.AsyncClient:
    global _client
    timeout = float(settings.copilot_studio_timeout_seconds or 90)
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=timeout)
    return _client


def _strip_markdown_fence(text: str) -> str:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I | re.S).strip()
    return raw


def extract_copilot_json_object(payload: Any) -> dict[str, Any]:
    """Normalize Copilot Studio / Power Automate output to one JSON object."""
    value = payload
    if isinstance(value, list):
        if not value:
            raise ValueError("Copilot Studio returned an empty array")
        value = value[0]

    if isinstance(value, dict):
        return value

    if not isinstance(value, str):
        raise ValueError(f"Copilot Studio returned unsupported payload type: {type(value).__name__}")

    raw = _strip_markdown_fence(value)
    try:
        parsed = json.loads(raw)
    except Exception:
        match = re.search(r"\{.*\}", raw, re.S)
        if not match:
            raise ValueError("Copilot Studio response did not contain a JSON object")
        parsed = json.loads(match.group(0))

    if isinstance(parsed, list):
        if not parsed:
            raise ValueError("Copilot Studio JSON decoded to an empty array")
        parsed = parsed[0]
        if isinstance(parsed, str):
            parsed = extract_copilot_json_object(parsed)

    if not isinstance(parsed, dict):
        raise ValueError("Copilot Studio response JSON was not an object")
    return parsed


async def parse_broadcast_filter(text: str, *, current_year: int | None = None) -> dict[str, Any]:
    """Call the Power Automate wrapper for the broadcast filter parser agent."""
    url = (settings.copilot_studio_broadcast_filter_url or "").strip()
    if not url:
        raise RuntimeError("COPILOT_STUDIO_BROADCAST_FILTER_URL is not configured")

    body: dict[str, Any] = {"text": text}
    if current_year:
        body["current_year"] = int(current_year)
        body["this_year"] = int(current_year)

    client = _get_client()
    resp: httpx.Response | None = None
    for attempt in range(_MAX_RETRIES + 1):
        resp = await client.post(url, json=body, headers={"Content-Type": "application/json"})
        if resp.status_code < 400 or resp.status_code not in _RETRYABLE_STATUSES:
            break
        if attempt == _MAX_RETRIES:
            break
        delay = _BASE_BACKOFF * (2 ** attempt)
        log.warning("Copilot Studio broadcast filter status=%d attempt=%d sleep=%.1fs", resp.status_code, attempt + 1, delay)
        await asyncio.sleep(delay)

    if resp is None:
        raise RuntimeError("Copilot Studio request was not sent")
    resp.raise_for_status()
    return extract_copilot_json_object(resp.json())
