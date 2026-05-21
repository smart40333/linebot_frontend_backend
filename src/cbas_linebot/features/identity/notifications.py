"""Customer-facing LINE notifications for identity events.

Centralised so every binding code-path (real-time `verify_identity`, cron
`pending_match_all`, admin manual bind) sends the same friendly greeting.
"""

from __future__ import annotations

import logging

from cbas_linebot.integrations import line_client
from cbas_linebot.storage.repos import message_log

log = logging.getLogger(__name__)


def _greeting_bound(cusname: str) -> str:
    return (
        "謝謝提供身分驗證，您的帳號已綁定。"
        "我們將只認此帳號為您本人，"
        "並僅於此視窗發送關於交易或是交割上的訊息"
    )


def _greeting_already_bound(cusname: str) -> str:
    name = (cusname or "").strip()
    salute = f"{name} 您好，" if name else "您好，"
    return (
        f"{salute}您之前已經完成身分綁定，不需要再重複驗證。\n"
        "您可以直接在這裡詢問可轉債下單、額度、交割款，或操作問題。"
    )


def _greeting_binding_status(bound: bool, cusname: str = "") -> str:
    if bound:
        name = (cusname or "").strip()
        salute = f"{name} 您好，" if name else "您好，"
        return f"{salute}您目前已完成身分綁定，可以直接使用 CBAS 相關服務。"
    return (
        "您目前尚未完成身分綁定。\n"
        "請直接傳送「您的姓名 + 開戶 Email」，我會協助您進行身分驗證。"
    )


def _greeting_pending_change(old_name: str, old_email: str, new_name: str, new_email: str) -> str:
    return (
        "您好，系統需與您的開戶留存 Email 進行身分交叉比對。\n\n"
        f"[原提供比對] {old_email or '（未填）'}\n"
        f"[新提供比對] {new_email or '（未填）'}\n\n"
        "請問是否確認使用**[新提供比對]**的信箱來進行本次身分驗證？\n"
        "確認使用新資料請回覆「是」，不更改請回覆「否」。"
    )


def _greeting_pending(name: str) -> str:
    label = (name or "").strip()
    salute = f"{label} 您好，" if label else "您好，"
    return (
        f"{salute}已收到您的姓名與 Email。\n"
        "目前資料庫尚未比對到您的開戶資料，已轉由專人核對。\n"
        "驗證完成後會立即在此通知您綁定成功，請稍候。"
    )


def _greeting_missing_email(name: str) -> str:
    return (
        "您好，身分綁定需要同時提供「姓名」與「開戶 Email」。\n"
        "目前只收到姓名，請再補傳您的開戶 Email。"
    )


def _greeting_missing_name(email: str) -> str:
    return (
        "您好，身分綁定需要同時提供「姓名」與「開戶 Email」。\n"
        "目前只收到 Email，請再補傳您的姓名。"
    )


async def _push_and_log(
    *, line_id: str, cusid: str | None, cusname: str | None, text: str,
) -> bool:
    """Internal: push to LINE + write to MessageLog. Failures don't raise."""
    try:
        await line_client.push_text(line_id, text)
    except Exception as exc:
        log.warning("push failed for %s: %s", line_id, exc)
        return False
    try:
        await message_log.insert(
            line_id=line_id, cusid=cusid, cusname=cusname,
            role="assistant", content=text,
        )
    except Exception:
        log.exception("failed to log greeting to MessageLog")
    return True


async def push_bind_success(
    *, line_id: str, cusid: str | None, cusname: str | None,
) -> bool:
    """Push the standard bind-success message to the customer."""
    return await _push_and_log(
        line_id=line_id, cusid=cusid, cusname=cusname,
        text=_greeting_bound(cusname or ""),
    )


async def push_bind_pending(
    *, line_id: str, name: str,
) -> bool:
    """Push the standard 'queued for human review' message."""
    return await _push_and_log(
        line_id=line_id, cusid=None, cusname=name,
        text=_greeting_pending(name),
    )


async def push_missing_email(
    *, line_id: str, name: str,
) -> bool:
    """Ask for Email when customer provided only a plausible name."""
    return await _push_and_log(
        line_id=line_id, cusid=None, cusname=name,
        text=_greeting_missing_email(name),
    )


async def push_missing_name(
    *, line_id: str, email: str,
) -> bool:
    """Ask for name when customer provided only an email address."""
    return await _push_and_log(
        line_id=line_id, cusid=None, cusname=None,
        text=_greeting_missing_name(email),
    )


async def push_already_bound(
    *, line_id: str, cusid: str | None, cusname: str | None,
) -> bool:
    """Push 'you're already bound' — used when an already-bound user
    re-submits their identity. Avoids re-queueing into Pending_Identify."""
    return await _push_and_log(
        line_id=line_id, cusid=cusid, cusname=cusname,
        text=_greeting_already_bound(cusname or ""),
    )


async def push_binding_status(
    *, line_id: str, bound: bool, cusid: str | None = None, cusname: str | None = None,
) -> bool:
    """Push an explicit answer to customer questions like '我綁定過了嗎？'."""
    return await _push_and_log(
        line_id=line_id, cusid=cusid, cusname=cusname,
        text=_greeting_binding_status(bound, cusname or ""),
    )


async def push_pending_change_confirm(
    *, line_id: str, old_name: str, old_email: str, new_name: str, new_email: str,
) -> bool:
    """Ask an unbound customer whether to replace prior pending identity data."""
    return await _push_and_log(
        line_id=line_id, cusid=None, cusname=new_name,
        text=_greeting_pending_change(old_name, old_email, new_name, new_email),
    )
