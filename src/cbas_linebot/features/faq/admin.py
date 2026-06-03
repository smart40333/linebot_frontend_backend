"""Admin REST endpoints for approved FAQ retrieval and review-only learning candidates.

The old DB-backed FAQ learning review table was removed with the History cleanup.
Learning candidates are now review-only; promoted FAQ changes should go through
the fixed Markdown/JSONL corpus and the explicit embedding import script.
"""

from __future__ import annotations

from datetime import date, datetime
import json
from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking

router = APIRouter(prefix="/api/faq", tags=["faq"])

VALID_LEARNING_REVIEW_DECISIONS = {"needs_review", "approve", "edit", "action_only", "identity_binding", "reject", "defer"}


class LearningReviewReq(BaseModel):
    candidate_id: int | None = None
    question: str
    llm_answer: str = ""
    admin_answer: str = ""
    llm_action: str = ""
    decision: str = "needs_review"
    category: str = ""
    notes: str = ""


class LearningAppendMdReq(BaseModel):
    candidate_id: int | None = None
    source_message_ids: list[int] = []
    markdown: str


class LearningIgnoreReq(BaseModel):
    candidate_id: int | None = None
    source_message_ids: list[int] = []
    question: str = ""
    reason: str = "operator_deleted_from_rag_queue"


FAQ_FINAL_PATH = Path(__file__).resolve().parents[4] / "learning_material" / "FAQ" / "cbas_faq_learning_final.md"
FAQ_IGNORED_PATH = Path(__file__).resolve().parents[4] / "learning_material" / "FAQ" / "cbas_faq_learning_ignored.jsonl"

def _query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return rows_as_dicts(cur)



def _reviewed_candidate_ids() -> set[int]:
    """Review persistence is disabled; the Admin queue is display-only."""
    return set()


def _final_faq_source_ids() -> set[int]:
    """MessageLog IDs already appended to the owner-maintained final FAQ Markdown."""
    try:
        text = FAQ_FINAL_PATH.read_text(encoding="utf-8")
    except FileNotFoundError:
        return set()
    except OSError:
        return set()
    return {int(m.group(1)) for m in re.finditer(r"MessageLog-(\d+)", text)}


def _ignored_faq_source_ids() -> set[int]:
    """MessageLog IDs the operator explicitly removed from the RAG learning queue."""
    ids: set[int] = set()
    try:
        lines = FAQ_IGNORED_PATH.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return ids
    except OSError:
        return ids
    for line in lines:
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        for value in item.get("source_message_ids") or []:
            try:
                ids.add(int(value))
            except (TypeError, ValueError):
                pass
        try:
            if item.get("candidate_id") is not None:
                ids.add(int(item["candidate_id"]))
        except (TypeError, ValueError):
            pass
    return ids


def _candidate_source_ids(row: dict[str, Any]) -> set[int]:
    ids: set[int] = set()
    raw_ids = row.get("SourceMessageIDs") or []
    if isinstance(raw_ids, (list, tuple, set)):
        for value in raw_ids:
            try:
                ids.add(int(value))
            except (TypeError, ValueError):
                pass
    candidate_id = row.get("CandidateID")
    try:
        if candidate_id is not None:
            ids.add(int(candidate_id))
    except (TypeError, ValueError):
        pass
    return ids


def filter_appended_candidates(rows: list[dict[str, Any]], appended_source_ids: set[int]) -> list[dict[str, Any]]:
    if not appended_source_ids:
        return rows
    return [row for row in rows if not (_candidate_source_ids(row) & appended_source_ids)]


def _normalize_markdown_block(markdown: str) -> str:
    block = (markdown or "").strip()
    if not block:
        raise HTTPException(400, "markdown is required")
    if not block.startswith("## "):
        raise HTTPException(400, "markdown must start with an FAQ heading")
    if "### question" not in block or "### answer" not in block:
        raise HTTPException(400, "markdown must include question and answer sections")
    if "請在此填入人工審核後答案" in block:
        raise HTTPException(400, "請先填入或確認 answer，不要 append placeholder")
    return block + "\n"


def filter_unreviewed_candidates(rows: list[dict[str, Any]], reviewed_ids: set[int]) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for row in rows:
        candidate_id = row.get("CandidateID")
        try:
            normalized_id = int(candidate_id) if candidate_id is not None else None
        except (TypeError, ValueError):
            normalized_id = None
        if normalized_id is not None and normalized_id in reviewed_ids:
            continue
        filtered.append(row)
    return filtered


async def _active_faq_context(limit: int = 8) -> str:
    sql = f"""
        SELECT TOP ({int(limit)}) Question, Answer, Category
        FROM dbo.FAQ
        WHERE Status = 'active'
        ORDER BY UpdatedAt DESC, FaqID DESC
    """
    rows = await run_blocking(_query, sql)
    parts: list[str] = []
    for r in rows:
        q = (r.get("Question") or "").strip()
        a = (r.get("Answer") or "").strip()
        cat = (r.get("Category") or "").strip()
        if q and a:
            parts.append(f"[{cat}] Q: {q}\nA: {a}")
    return "\n\n".join(parts)


async def _draft_answer(question: str, context: str = "") -> str:
    q = (question or "").strip()
    if not q:
        return ""
    if not settings.openai_api_key:
        return ""
    messages = [
        {
            "role": "system",
            "content": (
                "你是 CBAS LINE Bot 的 FAQ 草稿助理。"
                "請先嘗試回答客戶問題，但這只是給 Admin review 的草稿，"
                "不能假裝已確認未知規則。若資料不足，請明確寫『建議人工確認』。"
                "回答用繁體中文、簡潔、可直接讓 Admin 編修。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"已核准 FAQ 參考：\n{context or '（無）'}\n\n"
                f"客戶問題：{q}\n\n"
                "請產生一版 Admin 可 edit/approve 的建議回答。"
            ),
        },
    ]
    try:
        data = await openai_client.chat(
            messages=messages,
            model=settings.openai_chat_model,
            temperature=0.1,
        )
        return (data["choices"][0]["message"].get("content") or "").strip()
    except Exception as exc:
        return f"（LLM 草稿產生失敗：{exc.__class__.__name__}，請人工編修）"


QUESTION_MARKERS = (
    "?", "？", "請問", "如何", "怎麼", "可以", "能不能", "開戶", "履約", "權利金", "KYC",
)

QUOTA_MARKERS = (
    "額度", "有額度", "沒有額度", "還有額度", "可給", "可以給", "能給", "給幾張",
    "可以買幾張", "可買幾張", "能買幾張", "可以拆", "能拆", "留多久", "保留多久",
)


def _looks_like_quota_question(text: str) -> bool:
    clean = (text or "").strip()
    if not clean:
        return False
    if any(marker in clean for marker in QUOTA_MARKERS):
        return True
    return bool(re.search(r"(?<!\d)\d{4,6}(?!\d).{0,8}(有嗎|OK|ok|可以嗎)", clean))


def _row_dt(row: dict[str, Any]) -> datetime | None:
    value = row.get("CreatedAt")
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                pass
    return None


def _looks_like_learning_question(text: str) -> bool:
    clean = (text or "").strip()
    if len(clean) < 3:
        return False
    return any(marker in clean for marker in QUESTION_MARKERS)


def _conversation_key(row: dict[str, Any]) -> tuple[str, str]:
    line_id = str(row.get("LineID") or "")
    # TaskID is useful metadata, but in production it can churn between short
    # consecutive customer messages. FAQ learning should preserve customer
    # context by LineID + time window, not split every newly-created task.
    return (line_id, "conversation")


def _format_context_text(segment: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    for row in segment:
        role = str(row.get("Role") or "").lower()
        if role not in {"user", "assistant"}:
            continue
        content = (row.get("Content") or "").strip()
        if not content:
            continue
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _enrich_candidate_context(
    candidate: dict[str, Any],
    ordered_rows: list[dict[str, Any]],
    *,
    context_window_seconds: int = 600,
    max_context_messages: int = 10,
) -> None:
    """Attach nearby same-customer messages so reviewers see real context.

    The candidate question remains the concise learning target, while
    ContextText shows surrounding customer/assistant lines before and after the
    target segment. This matters when LINE/OA human replies are not captured and
    each customer message otherwise looks like a single isolated snippet.
    """
    line_id = candidate.get("LineID")
    source_ids = set(candidate.get("SourceMessageIDs") or [])
    source_rows = [r for r in ordered_rows if r.get("MessageID") in source_ids]
    source_dts = [_row_dt(r) for r in source_rows if _row_dt(r) is not None]
    if not line_id or not source_dts:
        return
    start = min(source_dts)
    end = max(source_dts)
    nearby: list[dict[str, Any]] = []
    for row in ordered_rows:
        if row.get("LineID") != line_id:
            continue
        role = str(row.get("Role") or "").lower()
        if role not in {"user", "assistant"}:
            continue
        dt = _row_dt(row)
        if dt is None:
            continue
        if (start - dt).total_seconds() <= context_window_seconds and (dt - end).total_seconds() <= context_window_seconds:
            nearby.append(row)
    if len(nearby) > max_context_messages:
        source_positions = [i for i, r in enumerate(nearby) if r.get("MessageID") in source_ids]
        center = source_positions[0] if source_positions else 0
        half = max_context_messages // 2
        lo = max(0, center - half)
        hi = min(len(nearby), lo + max_context_messages)
        lo = max(0, hi - max_context_messages)
        nearby = nearby[lo:hi]
    candidate["ContextText"] = _format_context_text(nearby)
    candidate["ConversationMessageCount"] = len(nearby)


def _candidate_from_segment(segment: list[dict[str, Any]]) -> dict[str, Any] | None:
    customer_rows = [
        r for r in segment
        if str(r.get("Role") or "").lower() == "user" and (r.get("Content") or "").strip()
    ]
    if not customer_rows:
        return None
    question = "\n".join((r.get("Content") or "").strip() for r in customer_rows)
    if not _looks_like_learning_question(question):
        return None
    task_types = {str(r.get("TaskType") or "").lower() for r in segment if r.get("TaskType")}
    if {"quota", "order"} & task_types or _looks_like_quota_question(question):
        return None
    answer_rows = [
        r for r in segment
        if str(r.get("Role") or "").lower() == "assistant" and (r.get("Content") or "").strip()
    ]
    answer = "\n".join((r.get("Content") or "").strip() for r in answer_rows)
    first = customer_rows[0]
    msg_ids = [int(r["MessageID"]) for r in segment if r.get("MessageID") is not None]
    last_seen = max((_row_dt(r) for r in segment if _row_dt(r) is not None), default=None)
    completeness = "complete_with_answer" if answer else "needs_more_context"
    return {
        "CandidateID": min(msg_ids) if msg_ids else None,
        "Question": question,
        "Answer": answer,
        "ProposedAnswer": "",
        "SeenCount": 1,
        "LastSeenAt": last_seen,
        "SampleCUSID": first.get("CUSID"),
        "SampleCUSNAME": first.get("CUSNAME"),
        "SampleTaskID": first.get("TaskID"),
        "SampleTaskType": first.get("TaskType"),
        "LineID": first.get("LineID"),
        "CustomerMessageCount": len(customer_rows),
        "ConversationMessageCount": len([
            r for r in segment if str(r.get("Role") or "").lower() in {"user", "assistant"}
        ]),
        "ContextText": _format_context_text(segment),
        "AnswerRole": "assistant" if answer else "",
        "Completeness": completeness,
        "SourceMessageIDs": msg_ids,
        "Source": "MessageLogContext",
        "ReviewStatus": "needs_review",
        "DraftMode": "context_answer" if answer else "context_only",
    }


def build_context_learning_candidates(
    rows: list[dict[str, Any]], *, max_gap_seconds: int = 180
) -> list[dict[str, Any]]:
    """Build FAQ-learning candidates from ordered MessageLog context.

    Consecutive customer messages are merged until an assistant/admin reply,
    a customer/task boundary, or a time gap indicates a new segment. Unanswered
    customer segments are surfaced for review but do not receive an artificial
    answer.
    """
    ordered = sorted(
        rows,
        key=lambda r: (
            _row_dt(r) or datetime.min,
            int(r.get("MessageID") or 0),
        ),
    )
    candidates: list[dict[str, Any]] = []
    current_key: tuple[str, str] | None = None
    current: list[dict[str, Any]] = []
    last_dt: datetime | None = None

    def flush() -> None:
        nonlocal current
        candidate = _candidate_from_segment(current)
        if candidate:
            candidates.append(candidate)
        current = []

    for row in ordered:
        role = str(row.get("Role") or "").lower()
        if role not in {"user", "assistant"}:
            continue
        key = _conversation_key(row)
        dt = _row_dt(row)
        gap_too_large = bool(last_dt and dt and (dt - last_dt).total_seconds() > max_gap_seconds)
        if current and (key != current_key or gap_too_large):
            flush()
        current_key = key
        current.append(row)
        last_dt = dt or last_dt
        if role == "assistant":
            flush()
            current_key = None
            last_dt = None
    if current:
        flush()
    for candidate in candidates:
        _enrich_candidate_context(candidate, ordered)
    return candidates


@router.get("/learning-candidates")
async def learning_candidates(
    day: str | None = Query(default=None, description="YYYY-MM-DD; default today"),
    limit: int = Query(default=50, ge=1, le=200),
    draft: bool = Query(default=True, description="Generate proposed answers for Admin review"),
    mode: str = Query(default="context", pattern="^(context|single)$"),
):
    """Return daily conversation snippets for owner FAQ-learning review.

    Default context mode groups MessageLog by customer/task/time window, so a
    customer who sends several short messages is reviewed as one complete
    question before any FAQ draft is suggested. Nothing is promoted directly to
    active FAQ from raw conversations.
    """
    target_day = day or date.today().isoformat()
    if mode == "single":
        sql = f"""
            SELECT TOP ({int(limit)})
                MIN(m.MessageID) AS CandidateID,
                m.Content AS Question,
                COUNT(*) AS SeenCount,
                MAX(m.CreatedAt) AS LastSeenAt,
                MAX(m.CUSID) AS SampleCUSID,
                MAX(m.CUSNAME) AS SampleCUSNAME,
                MAX(m.TaskID) AS SampleTaskID,
                MAX(t.TaskType) AS SampleTaskType
            FROM dbo.MessageLog m
            LEFT JOIN dbo.Task t ON t.TaskID = m.TaskID
            WHERE m.Role = 'user'
              AND CONVERT(date, m.CreatedAt) = ?
              AND LEN(LTRIM(RTRIM(m.Content))) >= 3
              AND ISNULL(t.TaskType, '') NOT IN ('quota', 'order')
              AND (
                    m.Content LIKE N'%?%'
                 OR m.Content LIKE N'%？%'
                 OR m.Content LIKE N'%怎麼%'
                 OR m.Content LIKE N'%如何%'
                 OR m.Content LIKE N'%可以%'
                 OR m.Content LIKE N'%能不能%'
                 OR m.Content LIKE N'%開戶%'
                 OR m.Content LIKE N'%履約%'
                 OR m.Content LIKE N'%權利金%'
                 OR m.Content LIKE N'%KYC%'
              )
            GROUP BY m.Content
            ORDER BY MAX(m.CreatedAt) DESC
        """
        rows = await run_blocking(_query, sql, (target_day,))
        rows = [r for r in rows if not _looks_like_quota_question(r.get("Question") or "")]
        rows = filter_unreviewed_candidates(rows, await run_blocking(_reviewed_candidate_ids))
        rows = filter_appended_candidates(rows, await run_blocking(_final_faq_source_ids))
        rows = filter_appended_candidates(rows, await run_blocking(_ignored_faq_source_ids))
        rows = rows[: int(limit)]
        context = await _active_faq_context() if draft and rows else ""
        draft_cap = min(len(rows), 20) if draft else 0
        for idx, row in enumerate(rows):
            row["ProposedAnswer"] = await _draft_answer(row.get("Question") or "", context) if idx < draft_cap else ""
            row["ReviewStatus"] = "needs_review"
            row["Source"] = "MessageLog"
            row["DraftMode"] = "llm" if idx < draft_cap else "blank"
        return {"date": target_day, "rows": rows, "draft": draft, "draft_cap": draft_cap, "mode": mode}

    fetch_limit = max(int(limit) * 20, int(limit))
    sql = f"""
        SELECT TOP ({fetch_limit})
            m.MessageID, m.LineID, m.CUSID, m.CUSNAME, m.Role, m.Content, m.TaskID, t.TaskType, m.CreatedAt
        FROM dbo.MessageLog m
        LEFT JOIN dbo.Task t ON t.TaskID = m.TaskID
        WHERE m.Role IN ('user', 'assistant')
          AND CONVERT(date, m.CreatedAt) = ?
          AND LEN(LTRIM(RTRIM(ISNULL(m.Content, N'')))) >= 1
        ORDER BY m.CreatedAt ASC, m.MessageID ASC
    """
    message_rows = await run_blocking(_query, sql, (target_day,))
    rows = build_context_learning_candidates(message_rows)
    rows = filter_unreviewed_candidates(rows, await run_blocking(_reviewed_candidate_ids))
    rows = filter_appended_candidates(rows, await run_blocking(_final_faq_source_ids))
    rows = filter_appended_candidates(rows, await run_blocking(_ignored_faq_source_ids))
    rows.sort(key=lambda r: r.get("LastSeenAt") or datetime.min, reverse=True)
    rows = rows[: int(limit)]

    draft_cap = 0
    if draft:
        # Prefer the actual recorded assistant/admin answer; if none exists,
        # generate an Admin-review-only draft so the owner can judge whether the
        # proposed FAQ answer is correct before appending it to Markdown.
        context = await _active_faq_context() if rows else ""
        for row in rows:
            if row.get("Answer"):
                row["ProposedAnswer"] = row["Answer"]
                row["DraftMode"] = "recorded_answer"
            else:
                row["ProposedAnswer"] = await _draft_answer(row.get("Question") or "", context)
                row["DraftMode"] = "llm_draft"
        draft_cap = sum(1 for row in rows if row.get("ProposedAnswer"))
    return {"date": target_day, "rows": rows, "draft": draft, "draft_cap": draft_cap, "mode": mode}


@router.post("/learning-append-md")
async def append_learning_markdown(req: LearningAppendMdReq):
    block = _normalize_markdown_block(req.markdown)
    source_ids = set(req.source_message_ids or [])
    if req.candidate_id is not None:
        source_ids.add(req.candidate_id)
    already_appended = await run_blocking(_final_faq_source_ids)
    if source_ids and (source_ids & already_appended):
        raise HTTPException(409, "candidate already appended to final FAQ Markdown")

    def _append() -> dict[str, Any]:
        FAQ_FINAL_PATH.parent.mkdir(parents=True, exist_ok=True)
        existing = ""
        if FAQ_FINAL_PATH.exists():
            existing = FAQ_FINAL_PATH.read_text(encoding="utf-8")
        prefix = "" if not existing or existing.endswith("\n\n") else ("\n" if existing.endswith("\n") else "\n\n")
        with FAQ_FINAL_PATH.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(prefix + block)
        return {"path": str(FAQ_FINAL_PATH), "appended_source_ids": sorted(source_ids), "bytes": len((prefix + block).encode("utf-8"))}

    result = await run_blocking(_append)
    return {"ok": True, **result}


@router.post("/learning-ignore")
async def ignore_learning_candidate(req: LearningIgnoreReq):
    source_ids = set(req.source_message_ids or [])
    if req.candidate_id is not None:
        source_ids.add(req.candidate_id)
    if not source_ids:
        raise HTTPException(400, "candidate_id or source_message_ids is required")

    def _append_ignore() -> dict[str, Any]:
        FAQ_IGNORED_PATH.parent.mkdir(parents=True, exist_ok=True)
        item = {
            "ignored_at": datetime.now().isoformat(timespec="seconds"),
            "candidate_id": req.candidate_id,
            "source_message_ids": sorted(source_ids),
            "question": (req.question or "")[:500],
            "reason": req.reason or "operator_deleted_from_rag_queue",
        }
        with FAQ_IGNORED_PATH.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
        return {"path": str(FAQ_IGNORED_PATH), "ignored_source_ids": sorted(source_ids)}

    result = await run_blocking(_append_ignore)
    return {"ok": True, **result}


@router.post("/learning-review")
async def save_learning_review(req: LearningReviewReq):
    if not req.question.strip():
        raise HTTPException(400, "question is required")
    decision = (req.decision or "needs_review").strip().lower()
    if decision not in VALID_LEARNING_REVIEW_DECISIONS:
        raise HTTPException(400, "invalid decision")
    raise HTTPException(
        410,
        "FAQ learning review DB writes are disabled. Edit learning_material/FAQ/cbas_faq_learning_final.md "
        "and re-import learning_material/FAQ/cbas_faq_embedding_corpus.jsonl instead.",
    )


@router.get("")
async def list_active_faq(limit: int = Query(default=100, ge=1, le=500)):
    sql = f"""
        SELECT TOP ({int(limit)})
            FaqID, Question, Answer, Category, Status, SourceFile, UpdatedAt
        FROM dbo.FAQ
        WHERE Status = 'active'
        ORDER BY UpdatedAt DESC, FaqID DESC
    """
    return {"rows": await run_blocking(_query, sql)}
