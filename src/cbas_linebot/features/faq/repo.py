"""FAQ + History + Knowledge repository."""

from __future__ import annotations

import json
from datetime import datetime

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


# ---------- FAQ ---------------------------------------------------------

def _faq_all_with_embeddings() -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT FaqID, Category, Question, Answer, EmbeddingJson
            FROM dbo.FAQ
            WHERE Status = 'active' AND EmbeddingJson IS NOT NULL
            """
        )
        return rows_as_dicts(cur)


async def faq_all_with_embeddings() -> list[dict]:
    rows = await run_blocking(_faq_all_with_embeddings)
    for r in rows:
        emb = r.get("EmbeddingJson")
        r["Embedding"] = json.loads(emb) if emb else None
    return rows


def _faq_insert(
    *,
    category: str | None,
    question: str,
    answer: str,
    source_file: str | None,
    embedding: list[float] | None,
    embedding_model: str | None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.FAQ
                (Category, Question, Answer, SourceFile, EmbeddingJson, EmbeddingModel)
            OUTPUT INSERTED.FaqID
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                category, question, answer, source_file,
                json.dumps(embedding) if embedding is not None else None,
                embedding_model,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def faq_insert(**kwargs) -> int:
    return await run_blocking(_faq_insert, **kwargs)


def _faq_keyword_search(query: str, limit: int = 3) -> list[dict]:
    """Lightweight active FAQ keyword fallback over approved FAQ only."""
    q = (query or "").strip()
    if not q:
        return []
    import re
    terms = [t for t in re.split(r"[\s，。！？!?、,.;；：:()（）]+", q) if len(t) >= 2]
    if not terms:
        terms = [q]
    clauses = []
    params: list[str] = []
    for term in terms[:5]:
        clauses.append("(Question LIKE ? OR Answer LIKE ? OR Category LIKE ?)")
        like = f"%{term}%"
        params.extend([like, like, like])
    sql = f"""
        SELECT TOP {int(limit)} FaqID, Category, Question, Answer
        FROM dbo.FAQ
        WHERE Status = 'active' AND ({' OR '.join(clauses)})
        ORDER BY UpdatedAt DESC, FaqID DESC
    """
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(sql, tuple(params))
        return rows_as_dicts(cur)


async def faq_keyword_search(query: str, limit: int = 3) -> list[dict]:
    return await run_blocking(_faq_keyword_search, query, limit)


# ---------- History -----------------------------------------------------

def _history_insert(
    *,
    customer_seq: str | None,
    customer_label: str | None,
    sender_type: str | None,
    sender_name: str | None,
    sent_at: datetime | None,
    message: str,
    embedding: list[float] | None,
    embedding_model: str | None,
    source_file: str | None,
) -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.History
                (CustomerSeq, CustomerLabel, SenderType, SenderName, SentAt,
                 Message, EmbeddingJson, EmbeddingModel, SourceFile)
            OUTPUT INSERTED.HistoryID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_seq, customer_label, sender_type, sender_name, sent_at, message,
                json.dumps(embedding) if embedding is not None else None,
                embedding_model, source_file,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def history_insert(**kwargs) -> int:
    return await run_blocking(_history_insert, **kwargs)


def history_count(customer_seq: str | None = None) -> int:
    """Synchronous; called from tools.py inside run_blocking."""
    with connect() as conn:
        cur = conn.cursor()
        if customer_seq:
            cur.execute(
                "SELECT COUNT(*) FROM dbo.History "
                "WHERE EmbeddingJson IS NOT NULL AND CustomerSeq = ?",
                (customer_seq,),
            )
        else:
            cur.execute(
                "SELECT COUNT(*) FROM dbo.History WHERE EmbeddingJson IS NOT NULL"
            )
        return int(cur.fetchone()[0])


def faq_count() -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT COUNT(*) FROM dbo.FAQ "
            "WHERE Status='active' AND EmbeddingJson IS NOT NULL"
        )
        return int(cur.fetchone()[0])


# ---------- KnowledgeDraft ---------------------------------------------

def _knowledge_draft_insert(
    *,
    title: str,
    category: str | None,
    proposed_q: str | None,
    proposed_a: str,
    risk_level: str,
    source_task_ids: str | None,
    source_msg_ids: str | None,
    why_it_matters: str | None,
) -> int:
    """Insert a review-pending KnowledgeDraft row.

    History-derived material must stay in this table until reviewed; customer-facing
    FAQ search only reads dbo.FAQ rows with Status='active'.
    """
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO dbo.KnowledgeDraft
                (Title, Category, ProposedQ, ProposedA, RiskLevel,
                 SourceTaskIDs, SourceMsgIDs, WhyItMatters, Status)
            OUTPUT INSERTED.DraftID
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                title, category, proposed_q, proposed_a, risk_level,
                source_task_ids, source_msg_ids, why_it_matters,
            ),
        )
        new_id = int(cur.fetchone()[0])
        conn.commit()
        return new_id


async def knowledge_draft_insert(**kwargs) -> int:
    return await run_blocking(_knowledge_draft_insert, **kwargs)
