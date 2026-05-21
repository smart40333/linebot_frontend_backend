"""Smoke test only search_history."""

from __future__ import annotations

import asyncio
import faulthandler
import sys
import time
import traceback

faulthandler.enable()
sys.path.insert(0, "src")

from cbas_linebot.features.faq.search import search_history  # noqa: E402


async def main() -> None:
    print("calling search_history (first call -> cold cache)...", flush=True)
    try:
        t = time.perf_counter()
        r = await search_history("中台按鈕沒跑出來", top_k=3)
        ms = int((time.perf_counter() - t) * 1000)
        print(f"OK ({r['count']} pool, {ms}ms)", flush=True)
        for hit in r["results"]:
            print(f"  {hit['score']:.3f}  {hit['snippet'][:80]!r}")

        print("\nsecond call (warm cache)...", flush=True)
        t = time.perf_counter()
        r = await search_history("CBAS下單", top_k=3)
        ms = int((time.perf_counter() - t) * 1000)
        print(f"OK ({r['count']} pool, {ms}ms)", flush=True)
        for hit in r["results"]:
            print(f"  {hit['score']:.3f}  {hit['snippet'][:80]!r}")
    except BaseException as exc:
        print(f"BaseException: {type(exc).__name__}: {exc}", flush=True)
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
