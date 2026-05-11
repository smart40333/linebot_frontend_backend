"""Smoke-test search_faq + search_history latency and quality."""

from __future__ import annotations

import asyncio
import sys
import time

sys.path.insert(0, "src")

from cbas_linebot.features.faq.search import search_faq, search_history  # noqa: E402


async def main() -> None:
    print("\n=== search_faq ===")
    for q in ["CBAS可以零股嗎", "APP怎麼登入", "CB可以當沖嗎", "交割款怎麼算"]:
        t = time.perf_counter()
        r = await search_faq(q, top_k=3)
        ms = int((time.perf_counter() - t) * 1000)
        print(f"\nQ: {q}  ({r['count']} pool, {ms}ms)")
        for hit in r["results"]:
            print(f"  {hit['score']:.3f}  Q={hit['question'][:40]!r}")

    print("\n=== search_history ===")
    for q in ["中台按鈕沒跑出來", "CBAS下單流程", "帳戶開戶要等多久", "交割款怎麼繳"]:
        t = time.perf_counter()
        r = await search_history(q, top_k=3)
        ms = int((time.perf_counter() - t) * 1000)
        print(f"\nQ: {q}  ({r['count']} pool, {ms}ms)")
        for hit in r["results"]:
            print(f"  {hit['score']:.3f}  [{hit['sender_type']}] "
                  f"{hit['snippet'][:80]!r}")


if __name__ == "__main__":
    asyncio.run(main())
