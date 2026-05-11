"""Settlement intent handler — relay to back-office Teams + push receipt.

P0.5 rule (audit 2026-05-06): tell the customer 「已轉達結算人員」 *only*
when the Teams message was actually delivered (Power Automate returned 2xx).
On any failure (URL missing, network error, non-2xx) we record the relay as
failed, push a softer acknowledgement that does NOT claim it was delivered,
and leave the case visible to admins via the relays dashboard.
"""

from __future__ import annotations

import logging

from cbas_linebot.features.settlement import repo
from cbas_linebot.integrations import admin_client, teams_client
from cbas_linebot.intents import IntentResult
from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

log = logging.getLogger(__name__)


REPLY_RELAYED = (
    "您的詢問已轉達結算同仁，他們會盡快與您確認，謝謝您的耐心。"
)
REPLY_RECEIVED_NOT_RELAYED = (
    "已收到您關於交割款的詢問。\n"
    "目前內部轉送暫時無法完成，已通知客服同仁手動處理，會盡快與您確認。"
)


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
    relay_id = await repo.insert(
        task_id=task_id, line_id=line_id, cusid=cusid, cusname=cusname,
        category="settlement",
        summary=intent.summary or text[:60],
        original_text=text,
    )
    payload = {
        "relay_id": relay_id,
        "category": "settlement",
        "cusid": cusid, "cusname": cusname, "line_id": line_id,
        "summary": intent.summary or text[:60],
        "original_text": text,
    }
    ok, response = await teams_client.relay(payload)

    if ok:
        await repo.mark_sent(relay_id, response)
        reply_text = REPLY_RELAYED
        admin_client.notify_feed(
            "SETTLEMENT", f"#{relay_id} relayed → settlement Teams",
        )
    else:
        # NOT delivered to Teams → never claim it was.
        await repo.mark_failed(relay_id, response)
        reply_text = REPLY_RECEIVED_NOT_RELAYED
        await handoff_log.insert(
            task_id=task_id, line_id=line_id, cusid=cusid,
            reason=f"settlement relay #{relay_id} failed: {response[:200]}",
        )
        admin_client.notify_feed(
            "SETTLEMENT-FAIL", f"#{relay_id} relay failed: {response[:120]}",
        )
        log.warning("settlement relay #%s failed: %s", relay_id, response)

    # Business rule 2026-05-11: settlement is not an order-trading or identity
    # verification flow, so the bot must not push LINE. Keep the original reply
    # in backend MessageLog/task state for audit/learning.
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="assistant", content=reply_text, task_id=task_id,
    )
    await task_repo.update(
        task_id, last_bot_text=reply_text,
        summary=f"settlement relay #{relay_id} {'sent' if ok else 'failed'}",
    )
    await task_repo.close(task_id, status="handoff")
