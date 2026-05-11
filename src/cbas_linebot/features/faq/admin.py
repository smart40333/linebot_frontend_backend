"""Admin REST endpoints for FAQ + Knowledge.

Mounted at /api/faq + /api/knowledge in admin_app.
FAQ learning is review-only: LLM drafts are suggestions for the Admin operator;
only explicit owner review rows are persisted, and nothing is promoted directly
to active FAQ from raw conversations.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking

router = APIRouter(prefix="/api/faq", tags=["faq"])


class LearningReviewReq(BaseModel):
    candidate_id: int | None = None
    question: str
    llm_answer: str = ""
    admin_answer: str = ""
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
    sql = """
    IF OBJECT_ID('dbo.FAQ_LearningReview', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.FAQ_LearningReview (
            ReviewID INT IDENTITY(1,1) PRIMARY KEY,
            CandidateID INT NULL,
            Question NVARCHAR(MAX) NOT NULL,
            LLMAnswer NVARCHAR(MAX) NULL,
            AdminAnswer NVARCHAR(MAX) NULL,
            Decision NVARCHAR(30) NOT NULL DEFAULT 'needs_review',
            Category NVARCHAR(100) NULL,
            Notes NVARCHAR(MAX) NULL,
            CreatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            UpdatedAt DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
        );
    END
    """
    _execute(sql)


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


@router.get("/learning-candidates")
async def learning_candidates(
    day: str | None = Query(default=None, description="YYYY-MM-DD; default today"),
    limit: int = Query(default=50, ge=1, le=200),
    draft: bool = Query(default=True, description="Generate LLM proposed answers for Admin review"),
):
    """Return daily conversation snippets for owner FAQ-learning review.

    Rows are candidates derived from MessageLog. LLM answers are draft-only and
    require Admin edit/approve/reject before becoming any production knowledge.
    """
    target_day = day or date.today().isoformat()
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
    context = await _active_faq_context() if draft and rows else ""
    # Keep the page responsive and avoid high token/API usage: draft only the
    # first 20 rows; the rest remain blank but editable.
    draft_cap = min(len(rows), 20) if draft else 0
    for idx, row in enumerate(rows):
        row["ProposedAnswer"] = await _draft_answer(row.get("Question") or "", context) if idx < draft_cap else ""
        row["ReviewStatus"] = "needs_review"
        row["Source"] = "MessageLog"
        row["DraftMode"] = "llm" if idx < draft_cap else "blank"
    return {"date": target_day, "rows": rows, "draft": draft, "draft_cap": draft_cap}


@router.post("/learning-review")
async def save_learning_review(req: LearningReviewReq):
    if not req.question.strip():
        raise HTTPException(400, "question is required")
    decision = (req.decision or "needs_review").strip().lower()
    if decision not in {"needs_review", "approve", "edit", "reject", "defer"}:
        raise HTTPException(400, "invalid decision")
    await run_blocking(_ensure_review_table)
    sql = """
        INSERT INTO dbo.FAQ_LearningReview
            (CandidateID, Question, LLMAnswer, AdminAnswer, Decision, Category, Notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    await run_blocking(
        _execute,
        sql,
        (
            req.candidate_id,
            req.question,
            req.llm_answer,
            req.admin_answer,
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
