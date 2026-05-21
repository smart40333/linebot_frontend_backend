"""Conversation orchestrator — classifier-then-dispatch architecture.

A single message from a customer flows through:

    1. resolve_customer  (DB lookup → bound? CUSID? CUSNAME?)
    2. log user message
    3. classify_message  (one cheap LLM call → Intent + extracted slots)
    4. router.dispatch   (deterministic Python; per-feature handler runs)

The handler owns the customer-facing reply: it pushes via line_client, writes
MessageLog, closes/updates the Task. The LLM is never asked to make decisions
about side effects — only classification and (inside handlers) phrasing or
slot extraction for sub-tasks.
"""

from __future__ import annotations

import logging

from cbas_linebot.features.identity import intake as identity_intake
from cbas_linebot.features.identity import repo as identity_repo
from cbas_linebot.features.order import handler as order_handler
from cbas_linebot.integrations import admin_client, line_client
from cbas_linebot.intents import Intent, classify_message
from cbas_linebot.intents.router import dispatch
from cbas_linebot.storage.repos import message_log, task as task_repo

log = logging.getLogger(__name__)

DEFAULT_FALLBACK_TEXT = "抱歉，目前無法處理您的請求，已通知客服同仁，會盡快回覆您。"
_FAQ_HINT_TERMS = (
    "cbas", "開戶", "下單", "刪單", "改單", "庫存", "權利金", "履約",
    "到期", "強贖", "賣回", "kyc", "扣款", "匯款", "手續費", "app",
    "登入", "拆解", "低於100", "轉cbas",
)


def _looks_like_faq_question(text: str) -> bool:
    s = (text or "").strip().lower()
    if not s:
        return False
    if any(term in s for term in _FAQ_HINT_TERMS):
        return True
    return any(mark in s for mark in ("?", "？", "嗎", "怎麼", "如何", "為什麼"))


async def _resolve_customer(line_id: str) -> dict:
    row = await identity_repo.get_by_line_id(line_id)
    if not row or not row.get("CUSID"):
        try:
            profile = await line_client.get_profile(line_id)
        except Exception:
            profile = {}
        display = profile.get("displayName") or (row or {}).get("LineName") or ""
        admin_client.notify_unbound(line_id, display)
        return {
            "line_id": line_id, "bound": False,
            "cusid": None, "cusname": None,
            "display_name": display,
        }
    return {
        "line_id": line_id, "bound": True,
        "cusid": row.get("CUSID"),
        "cusname": row.get("CUSNAME"),
        "email": row.get("Email"),
    }


async def _get_or_create_active_task(line_id: str, cusid: str | None) -> int:
    row = await task_repo.get_active(line_id)
    if row:
        return int(row["TaskID"])
    return await task_repo.create(
        line_id=line_id, cusid=cusid, task_type="unknown", status="active",
    )


async def _active_task_summary(line_id: str) -> dict | None:
    row = await task_repo.get_active(line_id)
    if not row:
        return None
    return {
        "type": row.get("TaskType"),
        "status": row.get("Status"),
        "summary": row.get("Summary") or "",
    }


async def _emergency_push(line_id: str, task_id: int) -> None:
    # Business rule 2026-05-11: generic emergency fallback is not a confirmed
    # order-trading or identity-verification reply, so keep LINE silent while
    # preserving the would-have-replied text for backend audit/learning.
    try:
        await message_log.insert(
            line_id=line_id, cusid=None, cusname=None,
            role="system", content=f"internal emergency fallback (not pushed to LINE): {DEFAULT_FALLBACK_TEXT}", task_id=task_id,
        )
        await task_repo.close(task_id, status="handoff")
    except Exception:
        log.exception("emergency log/close failed")


async def handle_user_message(
    *, line_id: str, text: str, line_message_id: str | None = None,
) -> None:
    """One LINE message → claim → classify → dispatch.

    Audit fix #2 (2026-05-06 follow-up, round 2): atomic webhook dedupe is
    now the FIRST action — before resolving the customer, before creating
    or fetching an active Task, before any LINE profile / admin notify
    side effects. The DB-level filtered unique index (migration 005) on
    `MessageLog(LineMessageID) WHERE Role='user'` rejects the duplicate
    INSERT, we return immediately, and the duplicate webhook produces
    zero observable side effects.

    cusid / cusname / task_id are backfilled onto the claim row via
    `attach_context` once they're resolved. When `line_message_id` is
    None (e.g. internal dispatch / tests), we skip the claim and write a
    normal user row after resolution — there's nothing to dedupe on.
    """
    # ── STEP 1: dedupe claim — must run before any other side effect ──
    claim_msg_id: int | None = None
    if line_message_id:
        claim_msg_id, duplicate = await message_log.claim_user_message(
            line_id=line_id, cusid=None, cusname=None, content=text,
            task_id=None, line_message_id=line_message_id,
        )
        if duplicate:
            log.info("dedupe: LINE webhook retry message_id=%s ignored",
                     line_message_id)
            return

    # ── STEP 2: resolve customer + active task (no-op for duplicates) ──
    cust = await _resolve_customer(line_id)
    cusid = cust.get("cusid")
    cusname = cust.get("cusname")
    task_id = await _get_or_create_active_task(line_id, cusid)

    # ── STEP 3: backfill or insert the user MessageLog row ──
    if claim_msg_id is not None:
        await message_log.attach_context(
            claim_msg_id, cusid=cusid, cusname=cusname, task_id=task_id,
        )
    else:
        # No line_message_id → no dedupe gate; write the row now.
        await message_log.insert(
            line_id=line_id, cusid=cusid, cusname=cusname,
            role="user", content=text, task_id=task_id,
            line_message_id=None,
        )

    await task_repo.update(task_id, last_user_text=text)

    # UAT round-4 deterministic identity gates:
    # 1) Answer binding-status questions like "我綁定過了嗎？" from DB state,
    #    without relying on the generic classifier/FAQ.
    # 2) Continue the unbound-user "replace pending identity data?" yes/no flow.
    state_task_id, state = await task_repo.get_active_state(line_id)
    if identity_intake.looks_like_binding_status_query(text):
        try:
            await identity_intake.handle_binding_status_query(
                line_id=line_id,
                bound=bool(cust.get("bound")),
                cusid=cusid,
                cusname=cusname,
                task_id=task_id,
            )
        except Exception:
            log.exception("identity binding status gate crashed")
            await _emergency_push(line_id, task_id)
        return

    if state_task_id == task_id:
        try:
            handled = await identity_intake.continue_pending_change_confirmation(
                line_id=line_id, text=text, task_id=task_id, state=state, cusname=cusname,
            )
        except Exception:
            log.exception("identity pending-change continuation crashed")
            await _emergency_push(line_id, task_id)
            return
        if handled:
            return

    # Deterministically handle name+email identity attempts before generic
    # classification. This blocks already-bound users from starting a new bind.
    try:
        handled_identity = await identity_intake.maybe_handle_identity(
            line_id=line_id, text=text, task_id=task_id, cusname=cusname,
        )
    except Exception:
        log.exception("identity intake gate crashed")
        await _emergency_push(line_id, task_id)
        return
    if handled_identity:
        return

    # P0.6 continuation gate: if the active task is parked on an order
    # CB-confirmation, route the customer's reply directly to the order
    # confirmation handler — skip the classifier (a "是" / "1" / a code
    # would otherwise be misread as an unrelated intent).
    state_task_id, state = await task_repo.get_active_state(line_id)
    order_state = (state.get("order") or {}) if state else {}
    if state_task_id == task_id and order_state.get("pending_confirmation"):
        # UAT round-3 follow-up: a stale order confirmation must not trap
        # unrelated messages forever. If the reply is clearly a greeting or a
        # topic change (quota / settlement / identity / help), cancel the stale
        # order draft and continue normal classification for THIS message.
        if order_handler.should_escape_pending_confirmation(text):
            await task_repo.update(
                task_id,
                state={},
                summary="order confirmation escaped by unrelated customer message",
            )
            await message_log.insert(
                line_id=line_id, cusid=cusid, cusname=cusname,
                role="system",
                content=(
                    "stale order pending_confirmation cancelled; "
                    "current customer message will be classified normally"
                ),
                task_id=task_id,
            )
            await task_repo.close(task_id, status="cancelled")
            task_id = await task_repo.create(
                line_id=line_id, cusid=cusid, task_type="unknown",
                status="active", summary="new message after cancelling stale order confirmation",
                last_user_text=text,
            )
            if claim_msg_id is not None:
                await message_log.attach_context(
                    claim_msg_id, cusid=cusid, cusname=cusname, task_id=task_id,
                )
        else:
            try:
                await order_handler.continue_confirmation(
                    text=text, line_id=line_id, cusid=cusid, cusname=cusname,
                    task_id=task_id, state=state, line_message_id=line_message_id,
                )
            except Exception:
                log.exception("order continue_confirmation crashed")
                await _emergency_push(line_id, task_id)
            return

    # Audit fix #3 (2026-05-06 follow-up): slot-fill continuation gate.
    # If the previous turn parked the order on missing slots (price /
    # quantity / bs), route the customer's reply to continue_slot_fill so
    # the prior partial state in StateJson can be merged with the new
    # values instead of being re-classified from scratch.
    if state_task_id == task_id and order_state.get("pending_slot_fill"):
        try:
            await order_handler.continue_slot_fill(
                text=text, line_id=line_id, cusid=cusid, cusname=cusname,
                task_id=task_id, state=state, line_message_id=line_message_id,
            )
        except Exception:
            log.exception("order continue_slot_fill crashed")
            await _emergency_push(line_id, task_id)
        return

    active_task = await _active_task_summary(line_id)
    try:
        intent_result = await classify_message(
            text=text,
            bound=bool(cust.get("bound")),
            cusname=cusname,
            active_task=active_task,
            line_id=line_id, cusid=cusid,
        )
        if intent_result.intent == Intent.UNCLEAR and _looks_like_faq_question(text):
            # UAT round-4: generic classifier often marked short business
            # questions as unclear. Route question-shaped CBAS/system/help text
            # to approved FAQ retrieval; FAQ handler still enforces threshold
            # and hands off instead of hallucinating on low-confidence matches.
            intent_result.intent = Intent.CBAS_QA
            intent_result.summary = intent_result.summary or "deterministic FAQ fallback"
        intent_result = order_handler.normalize_order_intent(intent_result, text=text)
    except Exception:
        log.exception("classifier crashed")
        await _emergency_push(line_id, task_id)
        return

    log.info("classified line=%s intent=%s confidence=%s",
             line_id[:12], intent_result.intent, intent_result.confidence)
    await task_repo.update(task_id, task_type=str(intent_result.intent.value))

    try:
        await dispatch(
            intent=intent_result, line_id=line_id, text=text,
            cusid=cusid, cusname=cusname, task_id=task_id,
            line_message_id=line_message_id,
        )
    except Exception:
        log.exception("dispatch crashed")
        await _emergency_push(line_id, task_id)
