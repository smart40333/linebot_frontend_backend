"""Fallback handler for `intent=unclear` (and crashed handlers).

Sends a short prompt asking the customer to rephrase, and logs a handoff.

UAT round-2 fix (2026-05-06): pure greetings / generic openers like "hi",
"午安", "有人嗎", "聯絡我們" used to get the long CLARIFY dump that listed
every possible service. That felt mechanical. We now detect greeting-
shaped messages and reply with a short friendly opener; the long CLARIFY
text is only used when the message looks like a genuine question we
couldn't parse.
"""

from __future__ import annotations

import logging
import re

from cbas_linebot.integrations import line_client
from cbas_linebot.intents import IntentResult
from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

log = logging.getLogger(__name__)


CLARIFY = (
    "不好意思，目前不太理解您的問題 😅\n"
    "您可以告訴我您要：下單、查詢額度、交割款、CBAS 商品問題、APP 操作問題嗎？\n"
    "或者直接傳「您的姓名 開戶 Email」完成身分綁定。"
)
FAILSAFE = "系統暫時無法處理，已通知客服同仁，會盡快與您聯繫。"

GREETING_REPLY = "您好，請問有需要什麼協助嗎？"

# Greeting-ish tokens. Match if the entire message after stripping spaces
# / punctuation is one of these (or contains one and is short).
_GREETING_TOKENS = frozenset({
    "hi", "hello", "hey", "yo", "thanks", "thank", "thx", "ok", "okay",
    "您好", "你好", "哈囉", "嗨", "嘿",
    "早安", "午安", "晚安", "早", "午", "晚",
    "有人嗎", "有人在嗎", "在嗎", "在不在",
    "聯絡我們", "聯絡客服", "客服", "請問",
    "謝謝", "感謝", "感恩", "辛苦了",
    "test", "測試",
})

_PUNCT_RX = re.compile(r"[\s\.,!?;:。，！？；：、~～]+")


def looks_like_greeting(text: str) -> bool:
    """Return True iff the message is a short greeting / generic opener.

    Heuristic: strip whitespace + common punctuation, then either
    (a) the whole stripped form is in the token set, OR
    (b) the message is ≤ 8 chars AND any token appears as a substring.
    """
    if not text:
        return False
    s = text.strip()
    if not s:
        return False
    norm = _PUNCT_RX.sub("", s).lower()
    if not norm:
        return False
    if norm in _GREETING_TOKENS:
        return True
    # very short messages that contain a greeting token
    if len(norm) <= 8:
        for tok in _GREETING_TOKENS:
            if tok in norm:
                return True
    return False


async def handle(
    *,
    intent: IntentResult,
    line_id: str,
    text: str,
    cusid: str | None,
    cusname: str | None,
    task_id: int,
    line_message_id: str | None = None,
) -> None:
    is_greeting = looks_like_greeting(text)
    reply = GREETING_REPLY if is_greeting else CLARIFY
    try:
        await line_client.push_text(line_id, reply)
    except Exception:
        log.exception("LINE push failed")
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="assistant", content=reply, task_id=task_id,
    )
    summary_prefix = "greeting" if is_greeting else "unclear"
    await task_repo.update(
        task_id, status="waiting_user", last_bot_text=reply,
        summary=f"{summary_prefix}: {intent.summary or text[:40]}",
    )


async def fallback(*, line_id: str, task_id: int, reason: str) -> None:
    """Used by router when a downstream handler crashes."""
    await handoff_log.insert(
        task_id=task_id, line_id=line_id, cusid=None, reason=reason,
    )
    try:
        await line_client.push_text(line_id, FAILSAFE)
    except Exception:
        log.exception("LINE push failed")
    await message_log.insert(
        line_id=line_id, cusid=None, cusname=None,
        role="assistant", content=FAILSAFE, task_id=task_id,
    )
    await task_repo.close(task_id, status="handoff")
