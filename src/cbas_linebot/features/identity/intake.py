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

# Require a real-looking email domain with an alphabetic TLD. Trader order
# prices such as ``B*20@101.05`` must not be mistaken for email addresses.
EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PROMPT_VERSION = "identity_classifier_v3"

_YES_TOKENS = {"是", "對", "好", "好啊", "可以", "沒錯", "確認", "要", "改", "修改", "yes", "y", "ok"}
_NO_TOKENS = {"否", "不是", "不", "不要", "不用", "不改", "先不要", "取消", "no", "n"}
_ACK_ONLY_TOKENS = {
    "好", "好的", "好喔", "好哦", "好啊", "收到", "了解", "瞭解", "知道", "明白",
    "清楚", "承", "承知", "謝謝", "感謝", "ok", "okay", "thanks", "thankyou",
}
_NON_NAME_TOKENS = _ACK_ONLY_TOKENS | {
    "第一題", "第二題", "第三題", "第四題", "第五題", "第六題",
    "題一", "題二", "題三", "題四", "題五", "問題", "回答", "簡答",
    "是的", "同意", "不同意", "權利金", "歸零", "重大事件", "提前到期",
    "可以麻煩", "麻煩", "請問", "開戶進度",
}


def _norm(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.、]+", "", (text or "").strip()).lower()


def _norm_name_token(text: str) -> str:
    return re.sub(r"[\s，。！？!?,.、：:；;（）()]+", "", (text or "").strip())


def _is_rejected_identity_name(name: str) -> bool:
    """Return True when a candidate is a form answer/label, not a real name."""
    s = _norm_name_token(name)
    if not s:
        return True
    if s in _NON_NAME_TOKENS:
        return True
    if re.fullmatch(r"第?[一二三四五六七八九十0-9０-９]+題", s):
        return True
    if re.fullmatch(r"[一二三四五六七八九十0-9０-９]+", s):
        return True
    if any(k in s for k in ("請問", "麻煩", "通知", "開戶", "進度", "Email", "email", "mail", "信箱", "您")):
        return True
    return False


def _valid_identity_name(name: str) -> str:
    """Normalize and validate a strict Chinese real-person-name candidate."""
    s = _norm_name_token(name)
    if not re.fullmatch(r"[\u4e00-\u9fff]{2,5}", s):
        return ""
    if _is_rejected_identity_name(s):
        return ""
    return s


def is_ack_only(text: str) -> bool:
    """Return True for short acknowledgements that are never identity data."""
    return _norm(text) in _ACK_ONLY_TOKENS


def _is_question_or_email_discussion(text: str) -> bool:
    s = (text or "").strip().lower()
    if not s:
        return False
    if any(mark in s for mark in ("?", "？", "嗎", "呢", "怎麼", "如何", "可不可以", "能不能", "請問")):
        return True
    # Mentioning the word email/mail without an actual address is discussion,
    # not identity data. E.g. "那我寄email嗎?" must not start binding.
    if ("email" in s or "mail" in s or "信箱" in s or "郵件" in s) and not EMAIL_RX.search(s):
        return True
    if any(k in s for k in ("通知多增", "多增一位", "mail通知", "email通知", "信箱通知")):
        return True
    return False


def _looks_like_official_identity_reply(text: str) -> bool:
    """Official LINE identity form replies may include question marks in prompts."""
    raw = text or ""
    if not EMAIL_RX.search(raw):
        return False
    if re.search(r"(?:您(?:的)?(?:大名|姓名|名字)|姓名|名字|客戶姓名|大名)\s*(?:是|：|:)?", raw):
        return True
    lines = [ln.strip() for ln in re.split(r"[\r\n]+", raw) if ln.strip()]
    for line in lines:
        if EMAIL_RX.search(line):
            continue
        if re.match(r"^\s*(?:\d+|[０-９]+|[一二三四五六七八九十]+)\s*(?:[\.．、)]|\s+)", line):
            if _clean_identity_name(line):
                return True
    return False


def extract_name_only_identity_attempt(text: str) -> str:
    """Return a plausible submitted name when the message has name only.

    This deliberately rejects questions/email discussions/orders. It exists so
    "您好，我是蕭清月" asks for Email instead of being queued as complete
    identity, while "那我寄email嗎?" is left to FAQ/unclear handling.
    """
    raw = (text or "").strip()
    if not raw or is_ack_only(raw) or EMAIL_RX.search(raw) or _is_question_or_email_discussion(raw):
        return ""
    if any(k in raw for k in ("買", "賣", "下單", "額度", "交割", "綁定了嗎", "驗證了嗎")):
        return ""

    s = raw
    s = re.sub(r"^(?:您好|你好|哈囉|嗨|hi|hello)[，,。\s]*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(?:我是|我叫|姓名(?:是|：|:)?|名字(?:是|：|:)?)\s*", "", s)
    s = s.strip(" ，,。；;：:")
    return _valid_identity_name(s)


def _clean_identity_email(candidate: str) -> str:
    """Normalize an extracted identity email.

    LINE identity prompts ask numbered questions. Customers often answer the
    second question as ``2.xxx@example.com``; the ``2.`` is the question number,
    not part of the email local-part.
    """
    s = (candidate or "").strip()
    s = re.sub(r"^\s*(?:\d+|[０-９]+)\s*[\.．、)]\s*", "", s)
    return s


def _extract_identity_email(text: str) -> str:
    m = EMAIL_RX.search(text or "")
    if not m:
        return ""
    return _clean_identity_email(m.group(0))


def extract_email_only_identity_attempt(text: str) -> str:
    """Return an email only when it is a real address and not a question."""
    raw = (text or "").strip()
    if _is_question_or_email_discussion(raw):
        return ""
    email = _extract_identity_email(raw)
    if not email:
        return ""
    # If text has obvious Chinese name plus email, this is not email-only.
    if extract_name_only_identity_attempt(EMAIL_RX.sub(" ", raw)):
        return ""
    return email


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
You are a strict binary classifier for CBAS LINE Bot identity binding.

The customer must provide BOTH:
1. a plausible real-person name, and
2. a complete email address.

Output STRICT JSON only, with these keys:
  is_identity: boolean
  name:        string  (extracted name; "" if not present)
  email:       string  (extracted email; "" if not present)

Rules:
- Set is_identity=true ONLY when BOTH name AND complete email address appear in
  the same message.
- A name-only self-introduction is NOT complete identity; return
  is_identity=false with extracted name only when a clear name is present.
- A message that merely mentions email/mail, such as "那我寄email嗎?", is a
  question/discussion, NOT identity data; return is_identity=false with empty
  name/email unless a real address is present.
- If the message looks like a question, complaint, order, quota/settlement
  request, or anything else, set is_identity=false.
- Do not infer or invent. If unsure, return false.
- Never treat form answers, acknowledgement words, or question labels as names.
  Examples of NOT names: "了解", "瞭解", "清楚", "承", "第二題", "第一題",
  "權利金", "歸零", "請問", "可以麻煩".
- If the text only contains an email plus acknowledgements/question answers, return
  is_identity=false, name="", email=<the email>.
- For numbered official-LINE replies, extract the name only from the name field
  (for example "1. 黃筱君" or "您的大名:余茹茵"), not from later answer fields.

Return JSON only — no commentary, no markdown.
"""


@dataclass
class Classification:
    is_identity: bool
    name: str
    email: str
    raw_output: dict


def _clean_identity_name(candidate: str) -> str:
    """Normalize a possible name extracted from name+email identity text."""
    s = EMAIL_RX.sub(" ", candidate or "")
    s = re.sub(r"(?m)^\s*(?:\d+|[０-９]+|[一二三四五六七八九十]+)\s*(?:[\.．、)]|\s+)", "", s)
    s = re.sub(r"(?:您(?:的)?(?:大名|姓名|名字)|姓名|名字|客戶姓名|大名)\s*(?:是|：|:)?", "", s)
    s = re.sub(r"^(?:您好|你好|哈囉|嗨|hi|hello)[，,。\s]*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(?:我是|我叫)\s*", "", s)
    s = re.sub(r"(?:email|e-mail|mail|信箱|郵件)\s*(?:是|：|:)?", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:是|否|yes|no|y|n|同意|不同意|簡答|問題|回答)", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"[\s，,。；;：:、]+", " ", s).strip()
    for m in re.finditer(r"[\u4e00-\u9fff]{2,5}", s):
        name = _valid_identity_name(m.group(0))
        if name:
            return name
    return ""


def extract_complete_identity_attempt(text: str) -> tuple[str, str] | None:
    """Extract a complete deterministic identity attempt from text.

    Wayne's current rule: do not treat arbitrary name-only text as identity.
    Only enter identity binding when the message contains a real email address;
    the literal word "email" without an address is discussion/question text.
    Supports one-line and LINE greeting list-style replies containing name,
    email, and yes/no answers.
    """
    raw = (text or "").strip()
    if not raw or is_ack_only(raw):
        return None
    if _is_question_or_email_discussion(raw) and not _looks_like_official_identity_reply(raw):
        return None
    email = _extract_identity_email(raw)
    if not email:
        return None
    lines = [ln.strip() for ln in re.split(r"[\r\n]+", raw) if ln.strip()]
    name = ""
    for line in lines:
        if EMAIL_RX.search(line):
            continue
        if "姓名" in line or "名字" in line or re.search(r"[\u4e00-\u9fff]{2,5}", line):
            name = _clean_identity_name(line)
            if name:
                break
    if not name:
        name = _clean_identity_name(raw)
    if not name:
        return None
    return name, email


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
            model=settings.openai_identity_model,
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
            name=_clean_identity_name(str(data.get("name") or "").strip()),
            email=_clean_identity_email(str(data.get("email") or "").strip()),
            raw_output=data,
        )
        # Defensive: even if the model says yes, require a plausible name and an
        # email-shaped string. Also block question/email-discussion wording.
        if out.is_identity and (
            not out.name
            or not EMAIL_RX.fullmatch(out.email)
            or _is_question_or_email_discussion(text)
        ):
            out = Classification(
                is_identity=False, name=out.name, email=out.email, raw_output=data
            )
        latency = int((time.perf_counter() - started) * 1000)
        await llm_run.insert(
            purpose="identity_classify",
            line_id=line_id,
            model=settings.openai_identity_model,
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
            model=settings.openai_identity_model,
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
    await task_repo.update(task_id, task_type="identity")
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
        admin_client.drop_unbound(line_id)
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
    if pending:
        pending_name = pending.get("Name") or ""
        pending_email = pending.get("Email") or ""
        if pending_name == name and pending_email == email:
            await notifications.push_bind_pending(line_id=line_id, name=name)
            await task_repo.update(
                task_id,
                state={},
                summary="same pending identity re-submitted; kept existing Pending_Identify row",
                last_bot_text="(系統推送 待驗證；同資料未重複新增)",
            )
            await task_repo.close(task_id, status="handoff")
            return {
                "matched": False,
                "queued": True,
                "same_pending": True,
                "pending_id": pending.get("PendingID"),
                "candidate_count": 0,
                "unbound_count": 0,
            }
        await notifications.push_pending_change_confirm(
            line_id=line_id,
            old_name=pending_name,
            old_email=pending_email,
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
            admin_client.drop_unbound(line_id)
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


async def _stop_if_uid_already_bound(*, line_id: str, task_id: int) -> bool:
    """Final firewall before sending any identity-verification prompt.

    The same UID/LineID may become bound between turns (admin/manual/sync path).
    Re-check immediately before asking for identity data or confirming pending
    identity replacement so an already-bound user is never asked to verify again.
    """
    current = await repo.get_by_line_id(line_id)
    if not current or not current.get("CUSID"):
        return False
    cusid = current["CUSID"]
    cusname = current.get("CUSNAME") or ""
    await notifications.push_already_bound(line_id=line_id, cusid=cusid, cusname=cusname)
    await task_repo.update(
        task_id,
        summary=f"identity prompt blocked by final already-bound UID firewall CUSID={cusid}",
        state={},
        last_bot_text="(系統推送 已綁定)",
    )
    await task_repo.close(task_id, status="done")
    admin_client.drop_unbound(line_id)
    return True


async def handle_binding_status_query(
    *, line_id: str, bound: bool, cusid: str | None, cusname: str | None, task_id: int,
) -> bool:
    await notifications.push_binding_status(
        line_id=line_id, bound=bound, cusid=cusid, cusname=cusname,
    )
    await task_repo.update(
        task_id,
        summary="answered binding status query",
        task_type="identity",
        last_bot_text="(系統推送 綁定狀態)",
    )
    await task_repo.close(task_id, status="done")
    return True


async def continue_pending_change_confirmation(
    *, line_id: str, text: str, task_id: int, state: dict, cusname: str | None = None,
) -> bool:
    identity_state = (state.get("identity") or {}) if state else {}

    # A stale identity follow-up must not consume fresh order instructions. In
    # production, bound customers with an old identity state sent order sheets
    # and received the "already bound" identity reply because the final UID
    # firewall ran before checking whether the new text was actually identity
    # data. Let order-shaped text continue through the normal order pipeline.
    try:
        from cbas_linebot.features.order import handler as order_handler
        if order_handler.looks_like_orderish_text(text):
            return False
    except Exception:
        log.exception("order-shaped guard in identity continuation failed")

    pending_name = identity_state.get("pending_email_for_name") or ""
    if pending_name:
        if await _stop_if_uid_already_bound(line_id=line_id, task_id=task_id):
            return True
        complete = extract_complete_identity_attempt(text)
        if complete:
            name, email = complete
            result = await _verify_and_bind_or_queue(
                line_id=line_id,
                name=name,
                email=email,
                original_text=text,
                task_id=task_id,
            )
            await message_log.insert(
                line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
                role="tool_call", tool_name="identity.intake",
                tool_args={"name": name, "email": email, "superseded_pending_name": pending_name},
                tool_result=result, task_id=task_id,
                content="identity intake complete pair after missing-email follow-up",
            )
            return True
        email = extract_email_only_identity_attempt(text) or (EMAIL_RX.search(text or "").group(0) if EMAIL_RX.search(text or "") else "")
        if email:
            result = await _verify_and_bind_or_queue(
                line_id=line_id,
                name=pending_name,
                email=email,
                original_text=f"{identity_state.get('original_text') or pending_name} {text}",
                task_id=task_id,
            )
            await message_log.insert(
                line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
                role="tool_call", tool_name="identity.intake",
                tool_args={"name": pending_name, "email": email},
                tool_result=result, task_id=task_id,
                content="identity intake after missing-email follow-up",
            )
            return True
        await notifications.push_missing_email(line_id=line_id, name=pending_name)
        await task_repo.update(task_id, status="waiting_user", last_bot_text="(系統推送 請補 Email)")
        return True

    pending_email = identity_state.get("pending_name_for_email") or ""
    if pending_email:
        if await _stop_if_uid_already_bound(line_id=line_id, task_id=task_id):
            return True
        complete = extract_complete_identity_attempt(text)
        if complete:
            name, email = complete
            result = await _verify_and_bind_or_queue(
                line_id=line_id,
                name=name,
                email=email,
                original_text=text,
                task_id=task_id,
            )
            await message_log.insert(
                line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
                role="tool_call", tool_name="identity.intake",
                tool_args={"name": name, "email": email, "superseded_pending_email": pending_email},
                tool_result=result, task_id=task_id,
                content="identity intake complete pair after missing-name follow-up",
            )
            return True
        name = extract_name_only_identity_attempt(text)
        if name:
            result = await _verify_and_bind_or_queue(
                line_id=line_id,
                name=name,
                email=pending_email,
                original_text=f"{text} {identity_state.get('original_text') or pending_email}",
                task_id=task_id,
            )
            await message_log.insert(
                line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
                role="tool_call", tool_name="identity.intake",
                tool_args={"name": name, "email": pending_email},
                tool_result=result, task_id=task_id,
                content="identity intake after missing-name follow-up",
            )
            return True
        await notifications.push_missing_name(line_id=line_id, email=pending_email)
        await task_repo.update(task_id, status="waiting_user", last_bot_text="(系統推送 請補姓名)")
        return True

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
        if await _stop_if_uid_already_bound(line_id=line_id, task_id=task_id):
            return True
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
    if is_ack_only(text):
        return False

    complete = extract_complete_identity_attempt(text)
    if complete:
        name, email = complete
        result = await _verify_and_bind_or_queue(
            line_id=line_id, name=name, email=email,
            original_text=text, task_id=task_id,
        )
        # Persist tool-call-style audit row so the same UI can display it
        await message_log.insert(
            line_id=line_id, cusid=result.get("cusid"), cusname=cusname,
            role="tool_call", tool_name="identity.intake",
            tool_args={"name": name, "email": email, "deterministic_email_gate": True},
            tool_result=result, task_id=task_id,
            content="identity intake (deterministic email gate)",
        )
        return True

    email_only = extract_email_only_identity_attempt(text)
    if email_only:
        if await _stop_if_uid_already_bound(line_id=line_id, task_id=task_id):
            return True
        await notifications.push_missing_name(line_id=line_id, email=email_only)
        await task_repo.update(
            task_id,
            status="waiting_user",
            summary="identity email received; awaiting name",
            state={"identity": {"pending_name_for_email": email_only, "original_text": text}},
            last_bot_text="(系統推送 請補姓名)",
        )
        return True

    # Do not spend the identity classifier on generic text. Wayne's current
    # boundary is explicit: identity binding may start only when a real email
    # address appears. The literal word "email" without an address is not enough.
    if not EMAIL_RX.search(text or ""):
        return False

    cls = await classify_identity_text(text, line_id=line_id)
    if not cls.is_identity:
        return False
    if not cls.name or not cls.email:
        return False  # incomplete identity is not enough to bind or queue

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
