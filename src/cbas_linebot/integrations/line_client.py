"""LINE Messaging API."""

from __future__ import annotations

import base64
import hashlib
import hmac

import httpx

from cbas_linebot.core.config import settings

_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=10.0)
    return _client


def verify_signature(body: bytes, signature: str) -> bool:
    if not settings.line_verify_signature:
        return True
    if not settings.line_channel_secret:
        return False
    mac = hmac.new(settings.line_channel_secret.encode("utf-8"), body, hashlib.sha256)
    expected = base64.b64encode(mac.digest()).decode("utf-8")
    return hmac.compare_digest(expected, signature)


async def push_text(user_id: str, text: str) -> None:
    client = get_client()
    resp = await client.post(
        "https://api.line.me/v2/bot/message/push",
        headers={
            "Authorization": f"Bearer {settings.line_channel_token}",
            "Content-Type": "application/json",
        },
        json={"to": user_id, "messages": [{"type": "text", "text": text}]},
    )
    resp.raise_for_status()


async def reply_text(reply_token: str, text: str) -> None:
    client = get_client()
    resp = await client.post(
        "https://api.line.me/v2/bot/message/reply",
        headers={
            "Authorization": f"Bearer {settings.line_channel_token}",
            "Content-Type": "application/json",
        },
        json={"replyToken": reply_token, "messages": [{"type": "text", "text": text}]},
    )
    resp.raise_for_status()


async def get_profile(user_id: str) -> dict:
    """Fetch a user's profile (displayName, pictureUrl, language).

    Returns an empty dict on failure (e.g. user has not added the bot as friend
    → LINE returns 404, which we don't want to crash the orchestrator over).
    """
    if not user_id or not settings.line_channel_token:
        return {}
    client = get_client()
    try:
        resp = await client.get(
            f"https://api.line.me/v2/bot/profile/{user_id}",
            headers={"Authorization": f"Bearer {settings.line_channel_token}"},
        )
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return {}
