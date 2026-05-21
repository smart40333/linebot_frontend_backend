"""Admin REST endpoints for FAQ + Knowledge.

Mounted at /api/faq + /api/knowledge in admin_app.
FAQ learning is review-only: LLM drafts are suggestions for the Admin operator;
only explicit owner review rows are persisted, and nothing is promoted directly
to active FAQ from raw conversations.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking

router = APIRouter(prefix="/api/faq", tags=["faq"])

VALID_LEARNING_REVIEW_DECISIONS = {"needs_review", "approve", "edit", "action_only", "identity_binding", "reject", "defer"}


REVIEW_TABLE_SCHEMA_SQL = """
        CREATE TABLE dbo.FAQ_LearningReview (
            ReviewID INT IDENTITY(1,1) PRIMARY KEY,
            CandidateID INT NULL,
            Question NVARCHAR(MAX) NOT NULL,
            LLMAnswer NVARCHAR(MAX) NULL,
            AdminAnswer NVARCHAR(MAX) NULL,
            LLMAction NVARCHAR(MAX) NULL,
            Decision NVARCHAR(30) NOT NULL DEFAULT 'needs_review',
            Category NVARCHAR(100) NULL,
            Notes NVARCHAR(MAX) NULL,
            CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            UpdatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
        );
"""


class LearningReviewReq(BaseModel):
    candidate_id: int | None = None
    question: str
    llm_answer: str = ""
    admin_answer: str = ""
    llm_action: str = ""
    decision: str = "needs_review"
    category: str = ""
    notes: str = ""


def _query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return rows_as_dicts(cur)


def _execute(sql: str, params: tuple = ()) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        rc = cur.rowcount
        conn.commit()
        return rc


def _ensure_review_table() -> None:
    sql = f"""
    IF OBJECT_ID('dbo.FAQ_LearningReview', 'U') IS NULL
    BEGIN
{REVIEW_TABLE_SCHEMA_SQL}
    END
    ELSE IF COL_LENGTH('dbo.FAQ_LearningReview', 'LLMAction') IS NULL
    BEGIN
        ALTER TABLE dbo.FAQ_LearningReview ADD LLMAction NVARCHAR(MAX) NULL;
    END
    """
    _execute(sql)


def _reviewed_candidate_ids() -> set[int]:
    sql = """
        IF OBJECT_ID('dbo.FAQ_LearningReview', 'U') IS NULL
            SELECT CAST(NULL AS INT) AS CandidateID WHERE 1 = 0
        ELSE
            SELECT DISTINCT CandidateID
            FROM dbo.FAQ_LearningReview
            WHERE CandidateID IS NOT NULL
    """
    rows = _query(sql)
    ids: set[int] = set()
    for row in rows:
        try:
            ids.add(int(row.get("CandidateID")))
        except (TypeError, ValueError):
            continue
    return ids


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
            model=settings.openai_cheap_model,
            temperature=0.1,
        )
        return (data["choices"][0]["message"].get("content") or "").strip()
    except Exception as exc:
        return f"（LLM 草稿產生失敗：{exc.__class__.__name__}，請人工編修）"


QUESTION_MARKERS = (
    "?", "？", "請問", "如何", "怎麼", "可以", "能不能", "額度", "開戶", "履約", "權利金", "KYC",
)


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
                MIN(MessageID) AS CandidateID,
                Content AS Question,
                COUNT(*) AS SeenCount,
                MAX(CreatedAt) AS LastSeenAt,
                MAX(CUSID) AS SampleCUSID,
                MAX(CUSNAME) AS SampleCUSNAME,
                MAX(TaskID) AS SampleTaskID
            FROM dbo.MessageLog
            WHERE Role = 'user'
              AND CONVERT(date, CreatedAt) = ?
              AND LEN(LTRIM(RTRIM(Content))) >= 3
              AND (
                    Content LIKE N'%?%'
                 OR Content LIKE N'%？%'
                 OR Content LIKE N'%怎麼%'
                 OR Content LIKE N'%如何%'
                 OR Content LIKE N'%可以%'
                 OR Content LIKE N'%能不能%'
                 OR Content LIKE N'%額度%'
                 OR Content LIKE N'%開戶%'
                 OR Content LIKE N'%履約%'
                 OR Content LIKE N'%權利金%'
                 OR Content LIKE N'%KYC%'
              )
            GROUP BY Content
            ORDER BY MAX(CreatedAt) DESC
        """
        rows = await run_blocking(_query, sql, (target_day,))
        rows = filter_unreviewed_candidates(rows, await run_blocking(_reviewed_candidate_ids))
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
            MessageID, LineID, CUSID, CUSNAME, Role, Content, TaskID, CreatedAt
        FROM dbo.MessageLog
        WHERE Role IN ('user', 'assistant')
          AND CONVERT(date, CreatedAt) = ?
          AND LEN(LTRIM(RTRIM(ISNULL(Content, N'')))) >= 1
        ORDER BY CreatedAt ASC, MessageID ASC
    """
    message_rows = await run_blocking(_query, sql, (target_day,))
    rows = build_context_learning_candidates(message_rows)
    rows = filter_unreviewed_candidates(rows, await run_blocking(_reviewed_candidate_ids))
    rows.sort(key=lambda r: r.get("LastSeenAt") or datetime.min, reverse=True)
    rows = rows[: int(limit)]

    draft_cap = 0
    if draft:
        # In context mode, prefer the actual recorded assistant/admin answer.
        # Do not fabricate an answer for incomplete segments; they must wait for
        # human review or more customer context.
        for row in rows:
            if row.get("Answer"):
                row["ProposedAnswer"] = row["Answer"]
                row["DraftMode"] = "recorded_answer"
            else:
                row["ProposedAnswer"] = ""
                row["DraftMode"] = "context_only"
        draft_cap = sum(1 for row in rows if row.get("ProposedAnswer"))
    return {"date": target_day, "rows": rows, "draft": draft, "draft_cap": draft_cap, "mode": mode}


@router.post("/learning-review")
async def save_learning_review(req: LearningReviewReq):
    if not req.question.strip():
        raise HTTPException(400, "question is required")
    decision = (req.decision or "needs_review").strip().lower()
    if decision not in VALID_LEARNING_REVIEW_DECISIONS:
        raise HTTPException(400, "invalid decision")
    await run_blocking(_ensure_review_table)
    sql = """
        INSERT INTO dbo.FAQ_LearningReview
            (CandidateID, Question, LLMAnswer, AdminAnswer, LLMAction, Decision, Category, Notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    await run_blocking(
        _execute,
        sql,
        (
            req.candidate_id,
            req.question,
            req.llm_answer,
            req.admin_answer,
            req.llm_action,
            decision,
            req.category,
            req.notes,
        ),
    )
    return {"ok": True, "decision": decision}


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
