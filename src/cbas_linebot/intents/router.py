"""Dispatch the classified IntentResult to a per-feature handler.

Each handler is a deterministic Python coroutine that:
  1. May make focused LLM calls for its sub-task (e.g. order slot filling).
  2. Performs DB writes / file writes.
  3. Pushes the customer-facing message itself via line_client.
  4. Updates Task / MessageLog as needed.

The handler returns nothing. Errors are caught here and fall back to a
handoff-to-human safety net.
"""

from __future__ import annotations

import logging
from typing import Awaitable, Callable

from cbas_linebot.features.faq import handler as faq_handler
from cbas_linebot.features.identity import handler as identity_handler
from cbas_linebot.features.order import handler as order_handler
from cbas_linebot.features.quota import handler as quota_handler
from cbas_linebot.features.settlement import handler as settlement_handler
from cbas_linebot.features.unclear import handler as unclear_handler
from cbas_linebot.intents import Intent, IntentResult

log = logging.getLogger(__name__)


HandlerFn = Callable[..., Awaitable[None]]


_DISPATCH: dict[Intent, HandlerFn] = {
    Intent.IDENTITY:    identity_handler.handle,
    Intent.ORDER:       order_handler.handle,
    Intent.QUOTA:       quota_handler.handle,
    Intent.SETTLEMENT:  settlement_handler.handle,
    Intent.CBAS_QA:     faq_handler.handle,
    Intent.SYSTEM_HELP: faq_handler.handle,    # FAQ + handoff covers system help
    Intent.UNCLEAR:     unclear_handler.handle,
}


async def dispatch(
    *,
    intent: IntentResult,
    line_id: str,
    text: str,
    cusid: str | None,
    cusname: str | None,
    task_id: int,
    line_message_id: str | None = None,
) -> None:
    fn = _DISPATCH.get(intent.intent, unclear_handler.handle)
    log.info("dispatch intent=%s cusid=%s line=%s",
             intent.intent, cusid, line_id[:12])
    try:
        await fn(
            intent=intent, line_id=line_id, text=text,
            cusid=cusid, cusname=cusname, task_id=task_id,
            line_message_id=line_message_id,
        )
    except Exception:
        log.exception("handler %s crashed", intent.intent)
        await unclear_handler.fallback(line_id=line_id, task_id=task_id,
                                       reason=f"handler crash: {intent.intent}")
