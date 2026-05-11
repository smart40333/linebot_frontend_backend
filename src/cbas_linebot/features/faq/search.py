"""FAQ + History semantic-search functions.

- Vectors loaded once into preallocated numpy arrays (cache invalidated by row count)
- Cosine via element-wise multiply + sum (avoids BLAS DLL conflict on Win/Py3.14/numpy2.3)
- History uses streaming cursor straight into preallocated matrix (avoids ~4 GB peak)
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

import numpy as np

from cbas_linebot.features.faq import repo
from cbas_linebot.integrations import openai_client
from cbas_linebot.storage.db_linebot import connect, run_blocking

DIM = 1536


@dataclass
class _VectorCache:
    matrix: np.ndarray
    norms: np.ndarray
    rows: list[dict]
    row_count: int


_FAQ_CACHE: _VectorCache | None = None
_HIST_CACHE: dict[str | None, _VectorCache] = {}
_LOCK: asyncio.Lock | None = None


def _get_lock() -> asyncio.Lock:
    global _LOCK
    if _LOCK is None:
        _LOCK = asyncio.Lock()
    return _LOCK


def _build_cache_from_rows(rows: list[dict]) -> _VectorCache:
    keep = [r for r in rows if r.get("Embedding")]
    if not keep:
        m = np.zeros((0, DIM), dtype=np.float32)
        n = np.zeros((0,), dtype=np.float32)
        return _VectorCache(matrix=m, norms=n, rows=[], row_count=0)
    arr = np.asarray([r["Embedding"] for r in keep], dtype=np.float32)
    norms = np.linalg.norm(arr, axis=1)
    norms[norms == 0] = 1.0
    return _VectorCache(matrix=arr, norms=norms, rows=keep, row_count=len(keep))


async def _get_faq_cache() -> _VectorCache:
    global _FAQ_CACHE
    async with _get_lock():
        live_count = await run_blocking(repo.faq_count)
        if _FAQ_CACHE is None or _FAQ_CACHE.row_count != live_count:
            rows = await repo.faq_all_with_embeddings()
            _FAQ_CACHE = _build_cache_from_rows(rows)
        return _FAQ_CACHE


def _stream_history_into_numpy(customer_seq: str | None) -> _VectorCache:
    where = "WHERE EmbeddingJson IS NOT NULL"
    params: tuple = ()
    if customer_seq:
        where += " AND CustomerSeq = ?"
        params = (customer_seq,)

    with connect() as conn:
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM dbo.History {where}", params)
        n = int(cur.fetchone()[0])
        if n == 0:
            return _VectorCache(matrix=np.zeros((0, DIM), dtype=np.float32),
                                norms=np.zeros((0,), dtype=np.float32),
                                rows=[], row_count=0)

        matrix = np.empty((n, DIM), dtype=np.float32)
        rows_meta: list[dict] = [None] * n  # type: ignore[list-item]
        cur.execute(
            f"SELECT HistoryID, CustomerSeq, CustomerLabel, SenderType, "
            f"SenderName, SentAt, Message, EmbeddingJson FROM dbo.History "
            f"{where}", params,
        )
        i = 0
        while True:
            chunk = cur.fetchmany(2000)
            if not chunk:
                break
            for r in chunk:
                emb_json = r[7]
                if not emb_json:
                    continue
                try:
                    matrix[i] = json.loads(emb_json)
                except Exception:
                    continue
                rows_meta[i] = {
                    "HistoryID": r[0],
                    "CustomerSeq": r[1],
                    "CustomerLabel": r[2],
                    "SenderType": r[3],
                    "SenderName": r[4],
                    "SentAt": r[5],
                    "Message": r[6],
                }
                i += 1

    if i < n:
        matrix = matrix[:i]
        rows_meta = rows_meta[:i]
    norms = np.linalg.norm(matrix, axis=1)
    norms[norms == 0] = 1.0
    return _VectorCache(matrix=matrix, norms=norms, rows=rows_meta, row_count=i)


async def _get_history_cache(customer_seq: str | None) -> _VectorCache:
    async with _get_lock():
        live_count = await run_blocking(repo.history_count, customer_seq)
        cached = _HIST_CACHE.get(customer_seq)
        if cached is None or cached.row_count != live_count:
            cache = await run_blocking(_stream_history_into_numpy, customer_seq)
            _HIST_CACHE[customer_seq] = cache
        return _HIST_CACHE[customer_seq]


async def _embed_query(query: str) -> np.ndarray | None:
    vecs = await openai_client.embed([query])
    if not vecs:
        return None
    return np.asarray(vecs[0], dtype=np.float32)


def _topk(cache: _VectorCache, qvec: np.ndarray, top_k: int) -> list[tuple[int, float]]:
    if cache.row_count == 0:
        return []
    qn = float(np.sqrt(float((qvec * qvec).sum()))) or 1.0
    products = cache.matrix * qvec  # broadcast (n, dim) * (dim,)
    raw = products.sum(axis=1, dtype=np.float32)
    scores = raw / (cache.norms * qn)
    n = scores.shape[0]
    top_k = min(top_k, n)
    if top_k <= 0:
        return []
    idx = np.argpartition(-scores, top_k - 1)[:top_k]
    idx = idx[np.argsort(-scores[idx])]
    return [(int(i), float(scores[i])) for i in idx]


async def search_faq(query: str, *, top_k: int = 3) -> dict:
    """Semantic search over `dbo.FAQ` (the curated knowledge base).
    Returns top_k matches with cosine score; sorted descending."""
    cache = await _get_faq_cache()
    if cache.row_count == 0:
        return {"ok": True, "count": 0, "results": []}
    qvec = await _embed_query(query)
    if qvec is None:
        return {"ok": False, "error": "embedding failed", "results": []}
    out = []
    for i, score in _topk(cache, qvec, top_k):
        r = cache.rows[i]
        out.append({
            "faq_id": r["FaqID"],
            "category": r.get("Category"),
            "question": r["Question"],
            "answer": r["Answer"],
            "score": round(score, 4),
        })
    return {"ok": True, "count": cache.row_count, "results": out}


async def search_history(
    query: str,
    *,
    customer_seq: str | None = None,
    top_k: int = 3,
) -> dict:
    """Semantic search over `dbo.History` (1 754 ingested past customer chats).
    Pass `customer_seq` to limit to a single customer."""
    cache = await _get_history_cache(customer_seq)
    if cache.row_count == 0:
        return {"ok": True, "count": 0, "results": []}
    qvec = await _embed_query(query)
    if qvec is None:
        return {"ok": False, "error": "embedding failed", "results": []}
    out = []
    for i, score in _topk(cache, qvec, top_k):
        r = cache.rows[i]
        out.append({
            "history_id": int(r["HistoryID"]),
            "customer_seq": r.get("CustomerSeq"),
            "customer_label": r.get("CustomerLabel"),
            "sender_type": r.get("SenderType"),
            "sent_at": str(r.get("SentAt")) if r.get("SentAt") else None,
            "snippet": (r.get("Message") or "")[:200],
            "score": round(score, 4),
        })
    return {"ok": True, "count": cache.row_count, "results": out}
