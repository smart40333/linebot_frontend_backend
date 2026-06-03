from __future__ import annotations

import asyncio
import json
from typing import Any

from cbas_linebot.features.analytics.pnl import PNL_OPENAI_MODEL, parse_pnl_query_ai

CASES: list[dict[str, Any]] = [
    {
        "text": "2024~2026，誰賺最多?",
        "expected": {"year": None, "period_start": "20240101", "period_end": "20261231", "time_scope": "range", "metric": "total_pnl", "ranking": "desc", "intent": "top_customers"},
    },
    {
        "text": "2024到2026虧損最慘的前5名",
        "expected": {"year": None, "period_start": "20240101", "period_end": "20261231", "time_scope": "range", "metric": "total_pnl", "ranking": "asc", "limit": 5},
    },
    {
        "text": "至今誰實物履約的損益最高",
        "expected": {"year": None, "period_start": None, "time_scope": "historical_to_date", "metric": "physical_pnl", "ranking": "desc"},
    },
    {
        "text": "今年至今賺最多的人前3名",
        "expected": {"year": 2026, "period_start": "20260101", "time_scope": "year_to_date", "metric": "total_pnl", "ranking": "desc", "limit": 3},
    },
    {
        "text": "2025年至今已實現賠最多前25名，限定12345這檔",
        "expected": {"year": 2025, "period_start": "20250101", "time_scope": "year_to_date", "metric": "realized_pnl", "ranking": "asc", "limit": 25, "security_code": "12345"},
    },
    {
        "text": "A123456789 2026損益",
        "expected": {"year": 2026, "period_start": "20260101", "period_end": "20260603", "time_scope": "year_to_date", "intent": "customer_detail", "metric": "total_pnl", "customer_id": "A123456789"},
    },
    {
        "text": "2026未實現獲利最高前10位",
        "expected": {"year": 2026, "period_start": "20260101", "period_end": "20260603", "time_scope": "year_to_date", "metric": "unrealized_pnl", "ranking": "desc", "limit": 10},
    },
    {
        "text": "2026實物履約虧最多前8名",
        "expected": {"year": 2026, "period_start": "20260101", "period_end": "20260603", "time_scope": "year_to_date", "metric": "physical_pnl", "ranking": "asc", "limit": 8},
    },
    {
        "text": "2026誰已實現損益最高",
        "expected": {"year": 2026, "period_start": "20260101", "period_end": "20260603", "time_scope": "year_to_date", "metric": "realized_pnl", "ranking": "desc"},
    },
    {
        "text": "2026賠最多的人前10名",
        "expected": {"year": 2026, "period_start": "20260101", "period_end": "20260603", "time_scope": "year_to_date", "metric": "total_pnl", "ranking": "asc", "limit": 10},
    },
]


def match_expected(parsed: dict[str, Any], expected: dict[str, Any]) -> tuple[bool, list[str]]:
    misses = []
    for key, value in expected.items():
        if parsed.get(key) != value:
            misses.append(f"{key}: expected {value!r}, got {parsed.get(key)!r}")
    return not misses, misses


async def main() -> None:
    report = []
    for i, case in enumerate(CASES, 1):
        parsed = await parse_pnl_query_ai(case["text"])
        ok, misses = match_expected(parsed, case["expected"])
        report.append({"round": i, "text": case["text"], "ok": ok, "misses": misses, "parsed": parsed})
    print(json.dumps({"model": PNL_OPENAI_MODEL, "total": len(report), "passed": sum(1 for r in report if r["ok"]), "failed": sum(1 for r in report if not r["ok"]), "rounds": report}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
