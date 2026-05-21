"""Identity intent handler.

Wraps the deterministic identity intake module. The classifier already
extracted name/email; we don't need a second LLM call here.
"""

from __future__ import annotations

from cbas_linebot.features.identity import intake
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
    complete = intake.extract_complete_identity_attempt(text)
    if complete:
        name, email = complete
    elif email and not name:
        # Keep the identity boundary simple: only real email-address text can
        # start a missing-name follow-up. Name-only classifier hallucinations
        # are ignored here; intake owns incomplete identity state.
        if await intake._stop_if_uid_already_bound(line_id=line_id, task_id=task_id):
            return
        from cbas_linebot.features.identity import notifications
        from cbas_linebot.storage.repos import task as task_repo

        await notifications.push_missing_name(line_id=line_id, email=email)
        await task_repo.update(
            task_id,
            status="waiting_user",
            summary="identity email received from intent handler; awaiting name",
            state={"identity": {"pending_name_for_email": email, "original_text": text}},
            last_bot_text="(系統推送 請補姓名)",
        )
        return
    elif not (name and email):
        return

    # Run the deterministic verify + bind / queue flow (no LLM).
    await intake._verify_and_bind_or_queue(
        line_id=line_id, name=name, email=email, original_text=text, task_id=task_id,
    )
