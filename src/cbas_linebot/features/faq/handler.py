"""FAQ / system_help intent handler.

P0.4 rule (audit 2026-05-06): customer-facing answers must come ONLY from
approved knowledge sources (currently `dbo.FAQ`). Historical chat search
(`dbo.History`) is reserved for the learning loop — clustering, draft
generation, admin reference — and must never be used as a direct retrieval
source for customer answers. A low-confidence FAQ match → hand off, do not
fall back to chat history.
"""

from __future__ import annotations

import logging

from cbas_linebot.features.faq import repo as faq_repo
from cbas_linebot.features.faq.search import search_faq
from cbas_linebot.integrations import openai_client
from cbas_linebot.intents import IntentResult
from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

log = logging.getLogger(__name__)

# Threshold for using an approved FAQ entry. Below this we hand off rather
# than risk a generic / wrong reply.
THRESHOLD_FAQ = 0.75

ANSWER_SYSTEM = """\
你是 CBAS LINE 客服。請依「已核可 FAQ」內容回答客戶。
規則：
- 回答只能根據提供的 FAQ 內容，不得編造或補充推測。
- 簡潔、有禮、繁體中文，不要 markdown。
- 不要重複客戶的問題。
- 結尾若需要可加一句「若還有其他問題歡迎再告訴我」。
"""

HANDOFF_TEXT = (
    "這個問題需要由專人協助，已將您的訊息轉給客服同仁，會盡快回覆您。"
)


async def _record_internal_reply(*, line_id: str, cusid: str | None, cusname: str | None,
                                 text: str, task_id: int, status: str) -> None:
    """Record would-have FAQ text internally without pushing LINE.

    Silent LLM/FAQ drafts are not real customer-facing assistant replies. Store
    them as system audit rows so FAQ learning does not treat them as human/OA
    answers.
    """
    await message_log.insert(
        line_id=line_id, cusid=cusid, cusname=cusname,
        role="system", content=f"internal FAQ draft (not pushed to LINE): {text}", task_id=task_id,
    )
    await task_repo.update(task_id, last_bot_text=text)
    await task_repo.close(task_id, status=status)


async def _phrase_answer(question: str, faq_q: str, faq_a: str) -> str:
    user_prompt = (
        f"# 客戶問題\n{question}\n\n"
        f"# 已核可 FAQ\nQ: {faq_q}\nA: {faq_a}"
    )
    try:
        resp = await openai_client.chat(
            messages=[
                {"role": "system", "content": ANSWER_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return resp["choices"][0]["message"].get("content", "").strip()
    except Exception:
        log.exception("answer phrasing failed")
        return faq_a or HANDOFF_TEXT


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
    # Approved-knowledge-only retrieval (per audit P0.4).
    # `search_history` is intentionally NOT used here — chat history is for
    # learning-loop draft generation, not direct customer answers.
    faq_res = await search_faq(text, top_k=1)
    top = (faq_res.get("results") or [None])[0]
    if top and top["score"] >= THRESHOLD_FAQ:
        answer = await _phrase_answer(text, top["question"], top["answer"])
        await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                    text=answer, task_id=task_id, status="done")
        return

    # Keyword fallback over approved FAQ only. This handles short Chinese UAT
    # questions where embedding cosine misses the threshold, while still never
    # using raw History/chat as production truth.
    keyword_rows = await faq_repo.faq_keyword_search(text, limit=1)
    if keyword_rows:
        row = keyword_rows[0]
        answer = await _phrase_answer(text, row["Question"], row["Answer"])
        await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                    text=answer, task_id=task_id, status="done")
        return

    # Below threshold or no match → hand off to a human, do not guess.
    top_score = top.get("score") if top else None
    await handoff_log.insert(
        task_id=task_id, line_id=line_id, cusid=cusid,
        reason=f"FAQ low confidence top_score={top_score}",
    )
    await _record_internal_reply(line_id=line_id, cusid=cusid, cusname=cusname,
                text=HANDOFF_TEXT, task_id=task_id, status="handoff")
