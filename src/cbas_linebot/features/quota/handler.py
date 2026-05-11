"""Quota intent handler — registers a credit/quota inquiry."""

from __future__ import annotations

import logging

from cbas_linebot.features.order import repo as order_repo
from cbas_linebot.features.quota import repo
from cbas_linebot.integrations import admin_client
from cbas_linebot.intents import IntentResult
from cbas_linebot.storage.repos import message_log, task as task_repo

log = logging.getLogger(__name__)

PROMPT_NOT_BOUND = (
    "查詢額度前需要先完成身分綁定，請以一行傳送：\n"
    "「您的姓名 開戶 Email」\n"
    "例如：王小明 abc@example.com"
)

PROMPT_NEED_CODE = (
    "請告訴我您想查詢的可轉債代號或名稱，例如：「36913 還有額度嗎」"
)


async def _record_backend_reply(*, line_id: str, cusid: str | None, cusname: str | None,
                                text: str, task_id: int,
                                terminal: bool = False) -> None:
    """Record the original quota reply internally without pushing LINE.

    Business rule 2026-05-11: only confirmed order-trading and identity
    verification flows may push LINE replies. Quota still records/admin-notifies,
    and keeps the assistant reply in MessageLog/task state for audit/learning.
    """
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="assistant", content=text, task_id=task_id,
    )
    await task_repo.update(task_id, last_bot_text=text)
    if terminal:
        await task_repo.close(task_id, status="done")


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
    if not cusid:
        await _record_backend_reply(line_id=line_id, cusid=None, cusname=cusname,
                                    text=PROMPT_NOT_BOUND, task_id=task_id)
        await task_repo.update(task_id, status="waiting_user",
                               summary="quota: customer not bound — awaiting identity")
        return

    code = intent.security_code.strip()
    cb_name = intent.security_name.strip()
    if code and not cb_name:
        cb = await order_repo.find_by_code(code)
        if cb:
            cb_name = cb["name"]
    if not code and cb_name:
        cb = await order_repo.find_by_code(cb_name)
        if cb:
            code = cb["code"]
            cb_name = cb["name"]

    if not code:
        await _record_backend_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                    text=PROMPT_NEED_CODE, task_id=task_id)
        await task_repo.update(task_id, status="waiting_user",
                               summary="quota: missing security_code")
        return

    error: str | None = None
    quota_id: int | None = None
    try:
        quota_id = await repo.insert_quota_asking(
            cusid=cusid, name=cusname or "", underlying=code,
            how_many=intent.quantity or 0, chat=text,
            underlying_name=cb_name or None,
        )
        ok = True
    except Exception as exc:
        error = str(exc); ok = False

    log_id = await repo.insert_log(
        task_id=task_id, line_id=line_id, cusid=cusid,
        security_code=code, security_name=cb_name or None,
        quantity=intent.quantity or 0,
        status="registered" if ok else "failed", error=error,
    )

    if ok:
        admin_client.notify_quota(f"{cusid} {code} {intent.quantity}張")
        reply = (
            f"已為您登記查詢「{cb_name or code}」"
            + (f" {intent.quantity} 張的額度" if intent.quantity else " 的額度")
            + "，後台會再為您確認，謝謝。"
        )
    else:
        reply = "暫時無法登記您的額度查詢，已通知後台同仁協助處理。"

    await _record_backend_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                                text=reply, task_id=task_id, terminal=True)
    await task_repo.update(task_id, summary=f"quota inquiry {code} qty={intent.quantity}")
