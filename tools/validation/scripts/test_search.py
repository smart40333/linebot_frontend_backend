"""Smoke-test approved FAQ semantic search latency and quality."""

from __future__ import annotations

import asyncio
import sys
import time

sys.path.insert(0, "src")

from cbas_linebot.features.faq.search import search_faq  # noqa: E402


async def main() -> None:
    for q in ["買進最低幾張？", "報價連結打不開", "權利金怎麼算？", "65歲可以開戶嗎？"]:
        t = time.perf_counter()
        result = await search_faq(q, top_k=3)
        ms = int((time.perf_counter() - t) * 1000)
        print(f"\nQ: {q}  ({result['count']} FAQ rows, {ms}ms)")
        for hit in result["results"]:
            corpus_id = hit.get("corpus_id") or hit.get("faq_id")
            print(f"  {hit['score']:.3f}  {corpus_id}  {hit['question'][:60]!r}")


if __name__ == "__main__":
    asyncio.run(main())
