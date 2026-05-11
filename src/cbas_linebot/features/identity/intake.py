"""Identity intake — deterministic verification flow that runs BEFORE the agent loop.

Two responsibilities:

1. `classify_identity_text(text)` — a small LLM call (cheap model, JSON output)
   that ONLY tells us:
     - is this message an identity-verification attempt? (bool)
     - if so, what is the name and email? (extracted strings)

2. `maybe_handle_identity(line_id, text, task_id)` — top-level gate. If the
   classifier says yes, run the deterministic Python verification + bind/pending
   flow and push the standard system message. Returns True when it handled the
   turn so the orchestrator can short-circuit and skip the agent loop.

The agent loop (LLM with tools) is NEVER asked to decide whether the customer
is bound; that question is now answered solely by Python code reading the DB.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass

from cbas_linebot.core.config import settings
from cbas_linebot.features.identity import notifications, repo
from cbas_linebot.integrations import admin_client, openai_client
from cbas_linebot.storage.repos import llm_run, message_log, task as task_repo

log = logging.getLogger(__name__)

EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PROMPT_VERSION = "identity_classifier_v1"

_YES_TOKENS = {"是", "對", "好", "好啊", "可以", "沒錯", "確認", "要", "改", "修改", "yes", "y", "ok"}
_NO_TOKENS = {"否", "不是", "不", "不要", "不用", "不改", "先不要", "取消", "no", "n"}


def _norm(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.、]+", "", (text or "").strip()).lower()


def looks_like_binding_status_query(text: str) -> bool:
    """Detect customer questions like '我綁定過了嗎？' without relying on LLM."""
    s = _norm(text)
    if not s:
        return False
    has_bind_word = any(w in s for w in ("綁定", "身分驗證", "身份驗證", "驗證"))
    has_query_word = any(w in s for w in ("了嗎", "過了嗎", "好了嗎", "完成", "有沒有", "是否", "狀態", "成功", "了沒", "沒"))
    return has_bind_word and has_query_word


def _is_yes(text: str) -> bool:
    return _norm(text) in _YES_TOKENS


def _is_no(text: str) -> bool:
    return _norm(text) in _NO_TOKENS

CLASSIFIER_SYSTEM = """\
You are a binary classifier. Given a single LINE chat message from a customer,
decide whether the customer is providing personal identity information for
account verification — specifically a real-person Chinese / English name AND
an email address.

Output STRICT JSON only, with these keys:
  is_identity: boolean
  name:        string  (extracted name; "" if not present)
  email:       string  (extracted email; "" if not present)

Rules:
- Set is_identity=true ONLY if BOTH a plausible person-name AND an email appear.
- If the message looks like a question, complaint, order, or anything else,
  set is_identity=false and leave name/email empty.
- Do not infer or invent. If unsure, return false.

Return JSON only — no commentary, no markdown.
"""


@dataclass
class Classification:
    is_identity: bool
    name: str
    email: str
    raw_output: dict


async def classify_identity_text(
    text: str, *, line_id: str | None = None,
) -> Classification:
    """Single LLM call to classify a message as identity / not."""
    started = time.perf_counter()
    input_data = {"system": CLASSIFIER_SYSTEM, "user": text}
    try:
        resp = await openai_client.chat(
            messages=[
                {"role": "system", "content": CLASSIFIER_SYSTEM},
                {"role": "user", "content": text or ""},
            ],
            model=settings.openai_cheap_model,
            temperature=0,
            response_format={"type": "json_object"},
        )
        msg = resp["choices"][0]["message"]
        raw = msg.get("content") or "{}"
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {}
        out = Classification(
            is_identity=bool(data.get("is_identity", False)),
            name=str(data.get("name") or "").strip(),
            email=str(data.get("email") or "").strip(),
            raw_output=data,
        )
        # Defensive: even if the model says yes, require email to match
        # an email-shaped string. Drops obvious hallucinations.
        if out.is_identity and not EMAIL_RX.fullmatch(out.email):
            out = Classification(
                is_identity=False, name=out.name, email=out.email, raw_output=data
            )
        latency = int((time.perf_counter() - started) * 1000)
        await llm_run.insert(
            purpose="identity_classify",
            line_id=line_id,
            model=settings.openai_cheap_model,
            prompt_version=PROMPT_VERSION,
            input_data=input_data,
            output_data=data,
            latency_ms=latency,
        )
        return out
    except Exception as exc:
        log.exception("identity classifier failed")
        await llm_run.insert(
            purpose="identity_classify",
            line_id=line_id,
            model=settings.openai_cheap_model,
            prompt_version=PROMPT_VERSION,
            input_data=input_data,
            error=str(exc),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return Classification(is_identity=False, name="", email="", raw_output={})


async def _verify_and_bind_or_queue(
    *, line_id: str, name: str, email: str, original_text: str, task_id: int,
) -> dict:
    """Pure Python: query LineID by (CUSNAME, Email). Bind if exactly one
    unbound match, otherwise queue Pending_Identify. Returns a small audit dict.

    UAT fix (2026-05-06): when the (Name, Email) row is ALREADY bound to the
    same LineID that just submitted, we short-circuit with a friendly
    "您已綁定" reply instead of re-queueing into Pending_Identify. Without
    this guard, an already-bound customer who re-sends their name + email
    accumulates orphan Pending rows that auto-match can never resolve
    (auto-match only binds rows whose LineID column is NULL).
    """
    current = await repo.get_by_line_id(line_id)
    if current and current.get("CUSID"):
        # UAT round-4: an already-bound LINE account may not start another
        # identity verification, even if the customer typed a different
        # name/email. Block the re-bind attempt and notify Admin for review.
        cusid = current["CUSID"]
        cusname = current.get("CUSNAME") or ""
        # UAT round-2 fix (2026-05-06): clean up any stale Pending rows
        # for this LineID. They're orphans now — the customer is already
        # bound via a different path; without this DELETE, the admin's
        # 待驗證 list grows every time a typo gets submitted.
        cleared_pending = await repo.pending_delete(line_id)
        await notifications.push_already_bound(
            line_id=line_id, cusid=cusid, cusname=cusname,
        )
        admin_client.notify_feed(
            "BIND-DUP",
            f"{cusid} attempted identity verification while already bound; submitted name={name} email={email}",
        )
        # Tell the dashboard to drop this LineID from the unbound queue.
        admin_client.fire("/internal/notify/unbound", {"line_id": line_id})
        await task_repo.update(
            task_id,
            summary=f"identity re-submitted; already bound CUSID={cusid}",
            last_bot_text="(系統推送 已綁定)",
        )
        await task_repo.close(task_id, status="done")
        return {
            "matched": False, "queued": False, "already_bound": True,
            "cusid": cusid, "cusname": cusname,
            "cleared_pending": cleared_pending,
        }

    pending = await repo.pending_get(line_id)
    if pending and (
        (pending.get("Name") or "") != name or (pending.get("Email") or "") != email
    ):
        await notifications.push_pending_change_confirm(
            line_id=line_id,
            old_name=pending.get("Name") or "",
            old_email=pending.get("Email") or "",
            new_name=name,
            new_email=email,
        )
        await task_repo.update(
            task_id,
            status="waiting_user",
            summary="confirm pending identity data replacement",
            state={
                "identity": {
                    "pending_change_confirmation": True,
                    "old_name": pending.get("Name") or "",
                    "old_email": pending.get("Email") or "",
                    "new_name": name,
                    "new_email": email,
                    "original_text": original_text,
                }
            },
            last_bot_text="(系統推送 確認是否修改待驗證資料)",
        )
        return {
            "matched": False, "queued": False, "pending_change_confirmation": True,
            "old_name": pending.get("Name"), "old_email": pending.get("Email"),
            "new_name": name, "new_email": email,
        }

    candidates = await repo.find_by_name_email(name, email)
    unbound_rows = [c for c in candidates if not c.get("LineID")]

    if len(unbound_rows) == 1:
        cusid = unbound_rows[0]["CUSID"]
        cusname = unbound_rows[0]["CUSNAME"]
        rc = await repo.bind_line_id_to_cusid(line_id, cusid)
        if rc > 0:
            await repo.pending_delete(line_id)
            await notifications.push_bind_success(
                line_id=line_id, cusid=cusid, cusname=cusname,
            )
            admin_client.notify_feed(
                "BIND", f"{cusid} ⇆ {line_id[:12]}… (deterministic)"
            )
            admin_client.fire("/internal/notify/unbound", {"line_id": line_id})
            await task_repo.update(task_id, summary=f"Bound CUSID={cusid}",
                                   last_bot_text="(系統推送 綁定成功)")
            await task_repo.close(task_id, status="done")
            return {"matched": True, "queued": False, "cusid": cusid, "cusname": cusname}

    # No unique unbound match → queue.
    # UAT round-2 fix (2026-05-06): replace any prior Pending row for
    # this LineID before inserting. Otherwise typos accumulate as orphan
    # rows that auto-match can never resolve. Effectively this enforces
    # "at most one Pending_Identify row per LineID at any time."
    replaced_count = await repo.pending_delete(line_id)
    pending_id = await repo.pending_insert(line_id, name, email, original_text)
    await notifications.push_bind_pending(line_id=line_id, name=name)
    admin_client.notify_pending(f"{name} / {email}")
    summary = (
        f"Queued for human review (replaced {replaced_count} prior)"
        if replaced_count
        else "Queued for human review"
    )
    await task_repo.update(task_id, summary=summary,
                           last_bot_text="(系統推送 待驗證)")
    await task_repo.close(task_id, status="handoff")
    return {
        "matched": False, "queued": True, "pending_id": pending_id,
        "replaced_pending": replaced_count,
        "candidate_count": len(candidates),
        "unbound_count": len(unbound_rows),
    }


async def handle_binding_status_query(
    *, line_id: str, bound: bool, cusid: str | None, cusname: str | None, task_id: int,
) -> bool:
    await notifications.push_binding_status(
        line_id=line_id, bound=bound, cusid=cusid, cusname=cusname,
    )
    await task_repo.update(
        task_id,
        summary="answered binding status query",
        last_bot_text="(系統推送 綁定狀態)",
    )
    await task_repo.close(task_id, status="done")
    return True


async def continue_pending_change_confirmation(
    *, line_id: str, text: str, task_id: int, state: dict, cusname: str | None = None,
) -> bool:
    identity_state = (state.get("identity") or {}) if state else {}
    if not identity_state.get("pending_change_confirmation"):
        return False

    if _is_no(text):
        reply = "好的，維持原本待驗證資料不變，已由專人協助核對，請稍候。"
        try:
            from cbas_linebot.integrations import line_client
            await line_client.push_text(line_id, reply)
        except Exception:
            log.exception("LINE push failed")
        await message_log.insert(
            line_id=line_id, cusid=None, cusname=cusname,
            role="assistant", content=reply, task_id=task_id,
        )
        await task_repo.close(task_id, status="done")
        return True

    if _is_yes(text):
        name = identity_state.get("new_name") or ""
        email = identity_state.get("new_email") or ""
        original_text = identity_state.get("original_text") or f"{name} {email}"
        await repo.pending_delete(line_id)
        pending_id = await repo.pending_insert(line_id, name, email, original_text)
        await notifications.push_bind_pending(line_id=line_id, name=name)
        admin_client.notify_pending(f"updated pending identity: {name} / {email}")
        await task_repo.update(
            task_id,
            state={},
            summary=f"Pending identity replaced PendingID={pending_id}",
            last_bot_text="(系統推送 待驗證資料已更新)",
        )
        await task_repo.close(task_id, status="handoff")
        return True

    reply = "請回覆「是」改成這次的新資料，或回覆「否」維持原本待驗證資料。"
    try:
        from cbas_linebot.integrations import line_client
        await line_client.push_text(line_id, reply)
    except Exception:
        log.exception("LINE push failed")
    await message_log.insert(
        line_id=line_id, cusid=None, cusname=cusname,
        role="assistant", content=reply, task_id=task_id,
    )
    await task_repo.update(task_id, status="waiting_user", last_bot_text=reply)
    return True


async def maybe_handle_identity(
    *, line_id: str, text: str, task_id: int, cusname: str | None = None,
) -> bool:
    """Pre-LLM gate. Returns True iff this message was an identity attempt and
    has been fully handled (push + DB ops done). The caller (orchestrator) skips
    the agent loop on True."""
    cls = await classify_identity_text(text, line_id=line_id)
    if not cls.is_identity:
        return False
    if not cls.name or not cls.email:
        return False  # let the agent prompt the customer for missing piece

    result = await _verify_and_bind_or_queue(
        line_id=line_id, name=cls.name, email=cls.email,
        original_text=text, task_id=task_id,
    )
    # Persist tool-call-style audit row so the same UI can display it
    await message_log.insert(
        line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
        role="tool_call", tool_name="identity.intake",
        tool_args={"name": cls.name, "email": cls.email},
        tool_result=result, task_id=task_id,
        content="identity intake (deterministic)",
    )
    return True
