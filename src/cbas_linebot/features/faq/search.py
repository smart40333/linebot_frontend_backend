"""Semantic search over the approved FAQ embedding corpus.

Only dbo.FAQ is searched. Raw chat History search was removed from runtime to
avoid stale or unapproved customer-facing answers.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import re

import numpy as np

from cbas_linebot.features.faq import repo
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import run_blocking

DIM = 1536


@dataclass
class _VectorCache:
    matrix: np.ndarray
    norms: np.ndarray
    rows: list[dict]
    row_count: int


_FAQ_CACHE: _VectorCache | None = None
_LOCK: asyncio.Lock | None = None


def _get_lock() -> asyncio.Lock:
    global _LOCK
    if _LOCK is None:
        _LOCK = asyncio.Lock()
    return _LOCK


def _empty_cache() -> _VectorCache:
    return _VectorCache(
        matrix=np.zeros((0, DIM), dtype=np.float32),
        norms=np.zeros((0,), dtype=np.float32),
        rows=[],
        row_count=0,
    )


def _build_cache_from_rows(rows: list[dict]) -> _VectorCache:
    keep = [r for r in rows if r.get("Embedding")]
    if not keep:
        return _empty_cache()
    matrix = np.asarray([r["Embedding"] for r in keep], dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1)
    norms[norms == 0] = 1.0
    return _VectorCache(matrix=matrix, norms=norms, rows=keep, row_count=len(keep))


async def _get_faq_cache() -> _VectorCache:
    global _FAQ_CACHE
    async with _get_lock():
        live_count = await run_blocking(repo.faq_count)
        if _FAQ_CACHE is None or _FAQ_CACHE.row_count != live_count:
            rows = await repo.faq_all_with_embeddings()
            _FAQ_CACHE = _build_cache_from_rows(rows)
        return _FAQ_CACHE


async def _embed_query(query: str) -> np.ndarray | None:
    vecs = await openai_client.embed([query])
    return np.asarray(vecs[0], dtype=np.float32) if vecs else None


def _topk(cache: _VectorCache, qvec: np.ndarray, top_k: int) -> list[tuple[int, float]]:
    if cache.row_count == 0:
        return []
    qn = float(np.sqrt(float((qvec * qvec).sum()))) or 1.0
    # Element-wise multiply avoids BLAS DLL issues seen on the Windows runtime.
    scores = (cache.matrix * qvec).sum(axis=1, dtype=np.float32) / (cache.norms * qn)
    top_k = min(max(int(top_k), 0), scores.shape[0])
    if top_k == 0:
        return []
    idx = np.argpartition(-scores, top_k - 1)[:top_k]
    idx = idx[np.argsort(-scores[idx])]
    return [(int(i), float(scores[i])) for i in idx]


def _normalize_text(text: str) -> str:
    return re.sub(r"[\s，。！？!?、,.;；：:()（）「」『』\"'`]+", "", text or "").lower()


def _lexical_score(query: str, row: dict) -> float:
    """Boost exact short customer phrases that are already curated aliases."""
    q = _normalize_text(query)
    if not q:
        return 0.0

    if row.get("CorpusID") == "FAQ-PREMIUM-BELOW-100":
        has_quote_context = any(token in q for token in ("百元報價", "百元價", "權利金", "報價"))
        has_negative_context = "負" in q or re.search(r"(^|[^0-9])-\\d", query or "")
        if has_quote_context and has_negative_context:
            return 0.99

    strong_fields = [row.get("Question") or ""]
    strong_fields.extend(row.get("Aliases") or [])
    for field in strong_fields:
        f = _normalize_text(field)
        if not f:
            continue
        if q == f:
            return 0.99
        if len(f) >= 4 and (f in q or q in f):
            return 0.86

    # Keywords are useful evidence, but they are broader than curated aliases.
    # Keep them below the semantic threshold so generic tokens like "百元報價"
    # do not override more specific FAQ rows.
    for field in row.get("Keywords") or []:
        f = _normalize_text(field)
        if f and len(f) >= 6 and (f in q or q in f):
            return 0.40
    return 0.0


async def search_faq(query: str, *, top_k: int = 3) -> dict:
    """Semantic search over approved dbo.FAQ rows."""
    cache = await _get_faq_cache()
    if cache.row_count == 0:
        return {"ok": True, "count": 0, "results": []}
    qvec = await _embed_query(query)
    if qvec is None:
        return {"ok": False, "error": "embedding failed", "results": []}

    results = []
    # Keep vector search as the broad candidate generator, then allow curated
    # aliases/keywords to rescue short exact phrases that embeddings under-score.
    candidates = dict(_topk(cache, qvec, max(top_k, min(cache.row_count, 10))))
    for i, row in enumerate(cache.rows):
        lexical = _lexical_score(query, row)
        if lexical > 0:
            candidates[i] = max(candidates.get(i, -1.0), lexical)

    ranked = sorted(candidates.items(), key=lambda item: item[1], reverse=True)[:top_k]
    for i, score in ranked:
        row = cache.rows[i]
        results.append({
            "faq_id": row["FaqID"],
            "corpus_id": row.get("CorpusID"),
            "category": row.get("Category"),
            "question": row["Question"],
            "answer": row["Answer"],
            "score": round(score, 4),
        })
    return {"ok": True, "count": cache.row_count, "results": results}
