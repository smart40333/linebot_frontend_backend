"""OpenAI Chat Completions + Embeddings client (httpx, no SDK).

Includes 429/5xx retry with exponential backoff. Honours Retry-After header.
"""

from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

from cbas_linebot.core.config import settings
from cbas_linebot.core.logging import get_logger

log = get_logger(__name__)

_client: httpx.AsyncClient | None = None
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
MAX_RETRIES = 5
BASE_BACKOFF = 1.5


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=60.0)
    return _client


async def _post_with_retry(url: str, json_body: dict, *, what: str) -> httpx.Response:
    client = get_client()
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }
    for attempt in range(MAX_RETRIES + 1):
        resp = await client.post(url, headers=headers, json=json_body)
        if resp.status_code < 400 or resp.status_code not in RETRYABLE_STATUSES:
            return resp
        if attempt == MAX_RETRIES:
            return resp
        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                delay = BASE_BACKOFF * (2 ** attempt)
        else:
            delay = BASE_BACKOFF * (2 ** attempt) * (0.7 + 0.6 * random.random())
        log.warning("OpenAI %s status=%d attempt=%d sleep=%.1fs",
                    what, resp.status_code, attempt + 1, delay)
        await asyncio.sleep(delay)
    return resp


async def chat(
    *,
    messages: list[dict],
    tools: list[dict] | None = None,
    tool_choice: str | dict | None = None,
    model: str | None = None,
    temperature: float = 0.2,
    response_format: dict | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "model": model or settings.openai_chat_model,
        "messages": messages,
        "temperature": temperature,
    }
    if tools:
        payload["tools"] = tools
        if tool_choice is not None:
            payload["tool_choice"] = tool_choice
    if response_format is not None:
        payload["response_format"] = response_format
    resp = await _post_with_retry(
        f"{settings.openai_base_url.rstrip('/')}/chat/completions",
        payload,
        what="chat",
    )
    resp.raise_for_status()
    return resp.json()


async def embed(texts: list[str], model: str | None = None) -> list[list[float]]:
    if not texts:
        return []
    resp = await _post_with_retry(
        f"{settings.openai_base_url.rstrip('/')}/embeddings",
        {"model": model or settings.openai_embedding_model, "input": texts},
        what="embed",
    )
    resp.raise_for_status()
    return [row["embedding"] for row in resp.json()["data"]]
