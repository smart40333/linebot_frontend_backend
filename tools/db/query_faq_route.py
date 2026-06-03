"""Query one customer question through the approved FAQ retrieval route."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from cbas_linebot.features.faq import repo as faq_repo  # noqa: E402
from cbas_linebot.features.faq.handler import THRESHOLD_FAQ  # noqa: E402
from cbas_linebot.features.faq.search import search_faq  # noqa: E402


def decode_query(raw: str) -> str:
    if raw.startswith("u:"):
        return raw[2:].encode("ascii").decode("unicode_escape")
    return raw


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", help="Question text. Prefix with u: for unicode escapes.")
    args = parser.parse_args()
    query = decode_query(args.query)

    res = await search_faq(query, top_k=3)
    top = (res.get("results") or [None])[0]
    if top and top["score"] >= THRESHOLD_FAQ:
        route = "semantic"
        selected = top
    else:
        keyword_rows = await faq_repo.faq_keyword_search(query, limit=1)
        route = "keyword" if keyword_rows else "handoff"
        selected = keyword_rows[0] if keyword_rows else None

    print(f"query={query}")
    print(f"threshold={THRESHOLD_FAQ}")
    print(f"route={route}")
    print("top3:")
    for hit in res.get("results", []):
        print(
            f"  {hit.get('score'):.4f}\t{hit.get('corpus_id')}\t"
            f"{hit.get('category')}\t{hit.get('question')}"
        )

    if not selected:
        print("selected=None")
        return

    corpus_id = selected.get("corpus_id") or selected.get("CorpusID")
    answer = selected.get("answer") or selected.get("Answer")
    question = selected.get("question") or selected.get("Question")
    print(f"selected={corpus_id}")
    print(f"selected_question={question}")
    print(f"answer={answer}")


if __name__ == "__main__":
    asyncio.run(main())
