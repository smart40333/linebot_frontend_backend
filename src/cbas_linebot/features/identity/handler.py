"""Identity intent handler.

Wraps the deterministic identity intake module. The classifier already
extracted name/email; we don't need a second LLM call here.
"""

from __future__ import annotations

from cbas_linebot.features.identity import intake, notifications
from cbas_linebot.intents import IntentResult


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
    name = (intent.name or "").strip()
    email = (intent.email or "").strip()
    if not name or not email:
        # Classifier flagged identity but slots incomplete — ask for the missing piece.
        await notifications.push_bind_pending(line_id=line_id, name=name)
        return

    # Run the deterministic verify + bind / queue flow (no LLM).
    await intake._verify_and_bind_or_queue(
        line_id=line_id, name=name, email=email, original_text=text, task_id=task_id,
    )
