"""Smoke-test the full approved FAQ answering route.

This exercises the same path as the LineBot FAQ handler:
semantic retrieval -> threshold check -> approved FAQ keyword fallback -> LLM phrasing.
It does not write task/message rows or push LINE messages.
"""

from __future__ import annotations

import asyncio
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from cbas_linebot.features.faq import repo as faq_repo  # noqa: E402
from cbas_linebot.features.faq.handler import THRESHOLD_FAQ, _phrase_answer  # noqa: E402
from cbas_linebot.features.faq.search import search_faq  # noqa: E402

CASES = [
    ("買進最低幾張？", "RFAQ-013"),
    ("報價連結打不開怎麼辦", "FAQ-QUOTE-LINK-ISSUE"),
    ("沒收到成交明細怎麼辦？", "RFAQ-045"),
    ("可以改價嗎？", "RFAQ-042"),
    ("CBAS 到期可以續約嗎？", "RFAQ-027"),
    ("轉換價去哪裡看？", "RFAQ-044"),
    ("權利金怎麼算？", "FAQ-PREMIUM-COST"),
    ("65歲可以開戶嗎？", "RFAQ-038"),
    ("KYC 可以幫我改積極型嗎？", "RFAQ-041"),
    ("CB競拍可以問你們嗎？", "FAQ-NONCBAS-SECURITIES"),
]

NEGATIVE_CASES = [
    "今天天氣如何？",
    "台積電明天會漲嗎？",
    "幫我推薦一檔股票",
    "我要查信用卡帳單",
]


async def resolve_faq(query: str, *, threshold: float) -> dict:
    semantic = await search_faq(query, top_k=3)
    top = (semantic.get("results") or [None])[0]
    if top and top["score"] >= threshold:
        return {"route": "semantic", "hit": top, "semantic": semantic}

    keyword_rows = await faq_repo.faq_keyword_search(query, limit=1)
    if keyword_rows:
        row = keyword_rows[0]
        return {
            "route": "keyword",
            "hit": {
                "faq_id": row["FaqID"],
                "corpus_id": row.get("CorpusID"),
                "category": row.get("Category"),
                "question": row["Question"],
                "answer": row["Answer"],
                "score": None,
            },
            "semantic": semantic,
        }

    return {"route": "handoff", "hit": None, "semantic": semantic}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip OpenAI chat phrasing and report the selected FAQ only.",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=THRESHOLD_FAQ,
        help="Override semantic acceptance threshold for calibration.",
    )
    args = parser.parse_args()

    lines = [
        "# FAQ Answering Smoke Test",
        "",
        f"- threshold: {args.threshold}",
        f"- cases: {len(CASES)}",
        "",
    ]
    route_pass = 0
    negative_pass = 0
    answered = 0

    for query, expected in CASES:
        resolved = await resolve_faq(query, threshold=args.threshold)
        hit = resolved["hit"]
        corpus_id = hit.get("corpus_id") if hit else None
        ok = corpus_id == expected
        route_pass += int(ok)
        lines.append(f"## {query}")
        lines.append(f"- expected: `{expected}`")
        lines.append(f"- route: `{resolved['route']}`")
        lines.append(
            f"- selected: `{corpus_id}` "
            f"score={hit.get('score') if hit else None} "
            f"result={'PASS' if ok else 'FAIL'}"
        )
        top_ids = [
            f"`{r.get('corpus_id')}`:{r.get('score')}"
            for r in resolved["semantic"].get("results", [])
        ]
        lines.append(f"- semantic_top3: {', '.join(top_ids)}")

        if hit:
            lines.append("- llm_answer:")
            if args.no_llm:
                lines.append("SKIPPED (--no-llm)")
            else:
                answer = await _phrase_answer(query, hit["question"], hit["answer"])
                answered += 1
                lines.append(answer.replace("\n", " "))
        else:
            lines.append("- llm_answer:")
            lines.append("HANDOFF")
        lines.append("")

    lines.append("# Negative Cases")
    lines.append("")
    for query in NEGATIVE_CASES:
        resolved = await resolve_faq(query, threshold=args.threshold)
        hit = resolved["hit"]
        corpus_id = hit.get("corpus_id") if hit else None
        ok = resolved["route"] == "handoff"
        negative_pass += int(ok)
        lines.append(f"## {query}")
        lines.append(f"- expected: `HANDOFF`")
        lines.append(f"- route: `{resolved['route']}`")
        lines.append(
            f"- selected: `{corpus_id}` "
            f"score={hit.get('score') if hit else None} "
            f"result={'PASS' if ok else 'FAIL'}"
        )
        top_ids = [
            f"`{r.get('corpus_id')}`:{r.get('score')}"
            for r in resolved["semantic"].get("results", [])
        ]
        lines.append(f"- semantic_top3: {', '.join(top_ids)}")
        lines.append("")

    lines.insert(4, f"- selected_pass: {route_pass}/{len(CASES)}")
    lines.insert(5, f"- negative_pass: {negative_pass}/{len(NEGATIVE_CASES)}")
    lines.insert(6, f"- answered: {answered}/{len(CASES)}")
    out = ROOT / "tools" / "db" / "faq_answering_smoke_report.md"
    out.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(str(out))
    print(
        f"selected_pass={route_pass}/{len(CASES)} "
        f"negative_pass={negative_pass}/{len(NEGATIVE_CASES)} "
        f"answered={answered}/{len(CASES)}"
    )


if __name__ == "__main__":
    asyncio.run(main())
