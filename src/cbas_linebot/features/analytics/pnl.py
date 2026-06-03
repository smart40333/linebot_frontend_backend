"""AI PnL analytics helpers for CBAS Admin.

This module is intentionally small and side-effect free for the first slice of
AI 損益分析.  Database/PCAX callers can feed CMoney rows into the selector; the
selector applies Wayne's chosen business rule:

    use the latest 轉換價格生效日期 that is <= ASSURR.DUEDATE.
"""

from __future__ import annotations

from datetime import date, datetime
import json
import re
from typing import Any, Iterable

from cbas_linebot.core.config import settings
from cbas_linebot.integrations import openai_client

CONVERSION_PRICE_TABLE = "可轉公司債基本資料"
CONVERSION_PRICE_RULE = "latest_effective_date_lte_due_date"
PNL_OPENAI_MODEL = "gpt-5.5"


def _norm_code(value: Any) -> str:
    return str(value or "").strip().upper()


def _parse_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y%m%d", "%Y/%m/%d", "%Y-%m-%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _parse_float(value: Any) -> float | None:
    text = str(value or "").strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _today(default_today: date | None = None) -> date:
    return default_today or datetime.now().date()


def _explicit_year_range(text: str) -> tuple[int, int] | None:
    match = re.search(r"(20\d{2})\s*(?:~|～|-|—|–|到|至)\s*(20\d{2})", str(text or ""))
    if not match:
        return None
    start, end = int(match.group(1)), int(match.group(2))
    if start > end:
        start, end = end, start
    return start, end


def _year_after_start(text: str) -> int | None:
    match = re.search(r"(20\d{2})\s*年?\s*(?:後|之後|以後|起|開始|以來)", str(text or ""))
    return int(match.group(1)) if match else None


def _pnl_sign_filter(text: str) -> str:
    raw = str(text or "")
    if re.search(r"(?:虧損|賠錢|負損益|負報酬|虧錢|輸錢|損失)", raw):
        return "loss"
    if re.search(r"(?:獲利客戶|賺錢|正損益|正報酬|盈利)", raw):
        return "profit"
    return "all"


def _has_explicit_metric(text: str) -> bool:
    return bool(re.search(r"(?:已實現|未實現|實物|履約|總損益|總獲利|總虧損|全部損益|整體損益)", str(text or "")))


def parse_pnl_query(text: str, *, default_year: int | None = None, default_today: date | None = None) -> dict[str, Any]:
    """Parse the first deterministic NL patterns for AI 損益分析.

    Time semantics:
    - explicit year without 至今 => selected full calendar year
    - 今年至今 / 2025年至今 => year start through today
    - bare 至今 / 迄今 / 到現在 => historical start through today; do not force current year
    """
    raw = str(text or "").strip()
    today = _today(default_today)
    today_key = today.strftime("%Y%m%d")
    year_range = _explicit_year_range(raw)
    after_start_year = _year_after_start(raw)
    year_match = re.search(r"(20\d{2})", raw)
    has_to_date = bool(re.search(r"(?:至今|迄今|到現在|到今天|截至今天|截至今日|目前為止)", raw))
    mentions_this_year = bool(re.search(r"今年", raw))
    if year_range:
        start_year, end_year = year_range
        year = None
        period_start = f"{start_year}0101"
        period_end = f"{end_year}1231"
        time_scope = "range"
    elif after_start_year:
        year = None
        period_start = f"{after_start_year}0101"
        period_end = today_key
        time_scope = "range"
    elif has_to_date and year_match:
        year = int(year_match.group(1))
        period_start = f"{year}0101"
        period_end = today_key
        time_scope = "year_to_date"
    elif has_to_date and mentions_this_year:
        year = _current_year(default_year)
        period_start = f"{year}0101"
        period_end = today_key
        time_scope = "year_to_date"
    elif has_to_date:
        year = None
        period_start = None
        period_end = today_key
        time_scope = "historical_to_date"
    else:
        year = int(year_match.group(1)) if year_match else default_year or datetime.now().year
        period_start = f"{year}0101"
        current_year = _current_year(default_year)
        if year >= current_year:
            period_end = today_key
            time_scope = "year_to_date"
        else:
            period_end = f"{year}1231"
            time_scope = "year"

    wants_list = bool(re.search(r"(?:有哪些|哪些|名單|列表|全部|所有)", raw))
    limit = 500 if wants_list else 10
    limit_match = re.search(r"前\s*(\d+)\s*(?:名|位)?", raw)
    if limit_match:
        limit = max(1, min(500, int(limit_match.group(1))))

    customer_id: str | None = None
    customer_match = re.search(r"\b([A-Z][0-9]{9}|[0-9]{6,12})\b", raw, re.I)
    if customer_match:
        value = customer_match.group(1).upper()
        if value != str(year):
            customer_id = value

    ranking = "asc" if re.search(r"(?:賠最多|虧最多|損失最多|最差|虧損|賠錢|負損益)", raw) else "desc"
    intent = "customer_detail" if customer_id else "top_customers"
    pnl_sign = _pnl_sign_filter(raw)
    return {
        "year": year,
        "period_start": period_start,
        "period_end": period_end,
        "time_scope": time_scope,
        "intent": intent,
        "metric": "physical_pnl" if re.search(r"實物|履約", raw) else ("unrealized_pnl" if re.search(r"未實現", raw) else ("realized_pnl" if re.search(r"已實現", raw) else "total_pnl")),
        "ranking": ranking,
        "limit": limit,
        "customer_id": customer_id,
        "pnl_sign": pnl_sign,
    }


PNL_QUERY_JSON_SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "pnl_query_parse",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "year": {"type": ["integer", "null"], "minimum": 2000, "maximum": 2100},
                "period_start": {"type": ["string", "null"]},
                "period_end": {"type": ["string", "null"]},
                "time_scope": {"type": "string", "enum": ["year", "year_to_date", "historical_to_date", "range"]},
                "intent": {"type": "string", "enum": ["top_customers", "customer_detail"]},
                "metric": {
                    "type": "string",
                    "enum": ["total_pnl", "realized_pnl", "unrealized_pnl", "physical_pnl"],
                },
                "ranking": {"type": "string", "enum": ["desc", "asc"]},
                "limit": {"type": "integer", "minimum": 1, "maximum": 500},
                "customer_id": {"type": ["string", "null"]},
                "security_code": {"type": ["string", "null"]},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                "pnl_sign": {"type": "string", "enum": ["all", "loss", "profit"]},
            },
            "required": [
                "year",
                "period_start",
                "period_end",
                "time_scope",
                "intent",
                "metric",
                "ranking",
                "limit",
                "customer_id",
                "security_code",
                "confidence",
                "pnl_sign",
            ],
        },
    },
}


def _current_year(default_year: int | None = None) -> int:
    return int(default_year or settings.this_year or settings.broadcast_filter_current_year or datetime.now().year)


def _sanitize_pnl_parse(parsed: dict[str, Any], *, raw_text: str, default_year: int | None = None) -> dict[str, Any]:
    fallback = parse_pnl_query(raw_text, default_year=default_year)
    year = parsed.get("year", fallback.get("year"))
    try:
        year = int(year) if year is not None else None
    except (TypeError, ValueError):
        year = fallback.get("year")
    if year is not None and (year < 2000 or year > 2100):
        year = fallback.get("year")

    time_scope = str(parsed.get("time_scope") or fallback.get("time_scope") or "year").lower()
    if time_scope not in {"year", "year_to_date", "historical_to_date", "range"}:
        time_scope = fallback.get("time_scope") or "year"

    def clean_date_key(value: Any) -> str | None:
        parsed_date = _parse_date(value)
        return parsed_date.strftime("%Y%m%d") if parsed_date else None

    period_start = clean_date_key(parsed.get("period_start")) or fallback.get("period_start")
    period_end = clean_date_key(parsed.get("period_end")) or fallback.get("period_end")
    year_range = _explicit_year_range(raw_text)
    after_start_year = _year_after_start(raw_text)
    if year_range:
        start_year, end_year = year_range
        year = None
        period_start = f"{start_year}0101"
        period_end = f"{end_year}1231"
        time_scope = "range"
    elif after_start_year:
        year = None
        period_start = f"{after_start_year}0101"
        period_end = datetime.now().strftime("%Y%m%d")
        time_scope = "range"
    elif time_scope == "year" and year is not None:
        period_start = f"{year}0101"
        current_year = _current_year(default_year)
        if year >= current_year:
            period_end = datetime.now().strftime("%Y%m%d")
            time_scope = "year_to_date"
        else:
            period_end = f"{year}1231"
    elif time_scope == "year_to_date" and year is not None:
        period_start = period_start or f"{year}0101"
        period_end = period_end or datetime.now().strftime("%Y%m%d")
    elif time_scope == "historical_to_date":
        period_start = None
        period_end = period_end or datetime.now().strftime("%Y%m%d")
        year = None
    elif time_scope == "range" and period_start and period_end:
        year = None

    limit = parsed.get("limit") or fallback["limit"]
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = fallback["limit"]
    limit = max(1, min(500, limit))

    ranking = str(parsed.get("ranking") or fallback["ranking"]).lower()
    if ranking not in {"asc", "desc"}:
        ranking = fallback["ranking"]

    metric = str(parsed.get("metric") or fallback["metric"]).lower()
    if metric not in {"total_pnl", "realized_pnl", "unrealized_pnl", "physical_pnl"}:
        metric = fallback["metric"]
    if not _has_explicit_metric(raw_text):
        metric = "total_pnl"

    customer_id = parsed.get("customer_id") or fallback.get("customer_id")
    customer_id = str(customer_id).strip().upper() if customer_id else None
    if customer_id and not re.fullmatch(r"[A-Z][0-9]{9}|[0-9]{6,12}", customer_id):
        customer_id = fallback.get("customer_id")

    security_code = parsed.get("security_code")
    security_code = str(security_code).strip().upper() if security_code else None
    if security_code and not re.fullmatch(r"[A-Z0-9]{4,10}", security_code):
        security_code = None

    intent = str(parsed.get("intent") or fallback["intent"]).lower()
    if customer_id:
        intent = "customer_detail"
    elif intent not in {"top_customers", "customer_detail"}:
        intent = fallback["intent"]

    confidence = parsed.get("confidence", 0)
    try:
        confidence = float(confidence)
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    pnl_sign = str(parsed.get("pnl_sign") or fallback.get("pnl_sign") or _pnl_sign_filter(raw_text)).lower()
    if pnl_sign not in {"all", "loss", "profit"}:
        pnl_sign = _pnl_sign_filter(raw_text)

    return {
        "year": year,
        "period_start": period_start,
        "period_end": period_end,
        "time_scope": time_scope,
        "intent": intent,
        "metric": metric,
        "ranking": ranking,
        "limit": limit,
        "customer_id": customer_id,
        "security_code": security_code,
        "confidence": confidence,
        "pnl_sign": pnl_sign,
    }


async def parse_pnl_query_ai(text: str, *, default_year: int | None = None) -> dict[str, Any]:
    """Parse AI 損益 natural language with the strongest configured OpenAI chat model.

    Deterministic parsing remains the safety fallback so Admin never blocks when
    OpenAI is unavailable.  The returned dict is sanitized before any SQL layer
    consumes it.
    """
    raw = str(text or "").strip()
    if not settings.openai_api_key:
        parsed = parse_pnl_query(raw, default_year=default_year)
        parsed["parse_source"] = "deterministic_no_openai_key"
        return parsed

    today = datetime.now().strftime("%Y-%m-%d")
    system = (
        "你是 CBAS Admin 的 AI 損益分析查詢解析器。"
        "請把繁體中文自然語言轉成 JSON，不要解釋。"
        "可理解：今年/今年至今/2025年至今/2025年後/2024~2026區間/單獨至今/去年/上半年/前N名/有哪些虧損客戶/賺最多/賠最多/已實現/未實現/實物履約/客戶ID/可轉債代號。"
        "ranking: 賺最多或獲利最高=desc；賠最多、虧最多、最差、虧損客戶=asc。pnl_sign: 問虧損/賠錢/負損益客戶=loss；問獲利/賺錢/正損益客戶=profit；其他=all。"
        "metric: 未明確指定已實現/未實現/實物履約時，一律用 total_pnl；已實現用 realized_pnl；未實現用 unrealized_pnl；實物履約用 physical_pnl。"
        "intent: 有 customer_id 時 customer_detail，否則 top_customers。"
        f"時間解析規則：『2024~2026』或『2024到2026』代表 range，year=null，period_start=20240101，period_end=20261231；『2025年後/2025之後/2025以來』代表從 20250101 到今天，year=null，time_scope=range；單獨『至今/迄今/到現在』代表 historical_to_date，year=null，period_start=null，period_end=今天，不可硬塞今年；『今年至今』或『2025年至今』代表 year_to_date，period_start=該年0101，period_end=今天；若使用者指定今年或未來年份（例如目前是2026且問2026），也以 year_to_date 查到今天，避免用未來年底價格；只有過去年份才是完整年度 year。未指定至今且無年份才使用 {_current_year(default_year)}。"
    )
    try:
        resp = await openai_client.chat(
            model=PNL_OPENAI_MODEL,
            temperature=1,
            response_format=PNL_QUERY_JSON_SCHEMA,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": raw},
            ],
        )
        content = resp["choices"][0]["message"].get("content") or "{}"
        parsed = _sanitize_pnl_parse(json.loads(content), raw_text=raw, default_year=default_year)
        parsed["parse_source"] = "openai"
        return parsed
    except Exception as exc:
        parsed = parse_pnl_query(raw, default_year=default_year)
        parsed["parse_source"] = "deterministic_fallback"
        parsed["parse_error"] = f"{exc.__class__.__name__}: {exc}"
        return parsed


def select_conversion_price(
    rows: Iterable[dict[str, Any]],
    *,
    cb_code: str,
    due_date: str | date,
) -> dict[str, Any] | None:
    """Return the conversion price effective for a CB on an ASSURR due date.

    Rule: among rows for ``cb_code``, pick the row with the latest
    ``轉換價格生效日期`` that is not later than ``due_date``.
    """
    target_code = _norm_code(cb_code)
    target_date = due_date if isinstance(due_date, date) else _parse_date(due_date)
    if not target_code or target_date is None:
        return None

    best: tuple[date, float] | None = None
    for row in rows:
        row_code = _norm_code(row.get("代號") or row.get("cb_code") or row.get("CBCODE"))
        if row_code != target_code:
            continue
        effective_date = _parse_date(row.get("轉換價格生效日期") or row.get("effective_date"))
        conversion_price = _parse_float(row.get("轉換價格(元)") or row.get("conversion_price"))
        if effective_date is None or conversion_price is None or effective_date > target_date:
            continue
        if best is None or effective_date > best[0]:
            best = (effective_date, conversion_price)

    if best is None:
        return None

    effective_date, conversion_price = best
    return {
        "cb_code": target_code,
        "conversion_price": conversion_price,
        "effective_date": effective_date.isoformat(),
        "source_table": CONVERSION_PRICE_TABLE,
        "rule": CONVERSION_PRICE_RULE,
    }
