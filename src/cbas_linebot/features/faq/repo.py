"""Repository helpers for the approved FAQ embedding corpus only.

Runtime FAQ retrieval reads dbo.FAQ. Raw chat learning tables were removed from the
active LineBot schema to avoid false-recall and stale learning paths.
"""

from __future__ import annotations

import json
import re

from cbas_linebot.storage.db_linebot import connect, rows_as_dicts, run_blocking


def _faq_all_with_embeddings() -> list[dict]:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT FaqID, CorpusID, Category, Question, Answer,
                   AliasesJson, KeywordsJson, EmbeddingJson
            FROM dbo.FAQ
            WHERE Status = 'active' AND EmbeddingJson IS NOT NULL
            ORDER BY FaqID
            """
        )
        return rows_as_dicts(cur)


async def faq_all_with_embeddings() -> list[dict]:
    rows = await run_blocking(_faq_all_with_embeddings)
    for row in rows:
        row["Embedding"] = json.loads(row["EmbeddingJson"])
        row["Aliases"] = json.loads(row.get("AliasesJson") or "[]")
        row["Keywords"] = json.loads(row.get("KeywordsJson") or "[]")
    return rows


def faq_count() -> int:
    with connect() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*)
            FROM dbo.FAQ
            WHERE Status = 'active' AND EmbeddingJson IS NOT NULL
            """
        )
        return int(cur.fetchone()[0])


def _faq_keyword_search(query: str, limit: int = 3) -> list[dict]:
    """Keyword fallback over approved FAQ fields only.

    Searches question, answer, category, aliases, and keywords. It intentionally
    does not search raw chat logs or any learning-draft table.
    """
    q = (query or "").strip()
    if not q:
        return []

    terms = [t for t in re.split(r"[\s，。！？!?、,.;；：:()（）]+", q) if len(t) >= 2]
    if not terms:
        terms = [q]

    clauses: list[str] = []
    params: list[str] = []
    for term in terms[:5]:
        clauses.append(
            "(Question LIKE ? OR Answer LIKE ? OR Category LIKE ? OR AliasesJson LIKE ? OR KeywordsJson LIKE ?)"
        )
        like = f"%{term}%"
        params.extend([like, like, like, like, like])

    sql = f"""
        SELECT TOP {int(limit)} FaqID, CorpusID, Category, Question, Answer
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
