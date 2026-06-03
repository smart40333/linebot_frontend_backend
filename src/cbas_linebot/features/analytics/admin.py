"""Admin endpoints for AI 損益分析."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from WCFAdox import PCAX

from cbas_linebot.features.analytics.pnl import (
    CONVERSION_PRICE_RULE,
    CONVERSION_PRICE_TABLE,
    parse_pnl_query_ai,
)
from cbas_linebot.storage import db_as400
from cbas_linebot.storage import db_linebot

router = APIRouter(prefix="/api/analytics/pnl", tags=["analytics-pnl"])


class PnlAiReq(BaseModel):
    text: str = Field(..., min_length=1, description="Natural-language PnL query")


PNL_COLUMNS = [
    "CUSNAME",
    "CUSID",
    "RealizedPnl",
    "UnrealizedPnl",
    "PhysicalPnl",
    "TotalPnl",
]

PNL_FORMULA: dict[str, Any] = {
    "total_pnl": "realized_pnl + physical_settlement_estimated_pnl + unrealized_pnl",
    "realized_pnl": "SUM(FSPFLIB.ASSURR.DIFAMT) WHERE DUEDATE within selected year, CANMODE <> '2', and original PRDID joins FSPFLIB.ASPROD.TXTYPE='ASO'",
    "physical_settlement_estimated_pnl": "ASSURR CANMODE='2' joined back to ASPROD by PRDID with TXTYPE='ASO'; estimate by underlying close and latest conversion price <= DUEDATE",
    "unrealized_pnl": "Annual unrealized PnL: ASO contracts valued by year-end historical CB close minus start basis, then minus segmented interest cost. Original qty uses ASPROD.CBTQTY; sell-down uses ASSURR.DEUQTY by ASSURR.DUEDATE.",
    "start_price_rule": "If ASPROD.TRDATE is inside the selected year, use ASPROD.CBTCOST as start basis. If the contract existed before the selected year, use selected-year January first valid CB historical close.",
    "conversion_price_rule": CONVERSION_PRICE_RULE,
    "conversion_price_source": CONVERSION_PRICE_TABLE,
}
CMONEY_ADOX_IP = "10.72.241.51"


def _clean(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, str):
        return value.strip()
    return value


def _rows_as_dicts(cur) -> list[dict[str, Any]]:
    cols = [str(c[0]).strip() for c in cur.description]
    return [{col: _clean(val) for col, val in zip(cols, row)} for row in cur.fetchall()]


def _row_get(row: dict[str, Any], key: str, default: Any = None) -> Any:
    if key in row:
        return row[key]
    upper_key = key.upper()
    for row_key, value in row.items():
        if str(row_key).upper() == upper_key:
            return value
    return default


def _normalize_pnl_summary_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        normalized.append(
            {
                "CUSNAME": _row_get(row, "CUSNAME", ""),
                "CUSID": _row_get(row, "CUSID", ""),
                "RealizedPnl": _row_get(row, "RealizedPnl", 0),
                "UnrealizedPnl": _row_get(row, "UnrealizedPnl", 0),
                "PhysicalPnl": _row_get(row, "PhysicalPnl", 0),
                "TotalPnl": _row_get(row, "TotalPnl", 0),
            }
        )
    return normalized


def _normalize_pnl_detail_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for row in rows:
        normalized.append(
            {
                "Type": _row_get(row, "Type", ""),
                "TradeDate": _row_get(row, "TradeDate", ""),
                "SettleDate": _row_get(row, "SettleDate", ""),
                "SeqNo": _row_get(row, "SeqNo", ""),
                "OriginalSeqNo": _row_get(row, "OriginalSeqNo", ""),
                "SecurityCode": _row_get(row, "SecurityCode", ""),
                "SecurityName": _row_get(row, "SecurityName", ""),
                "Qty": _row_get(row, "Qty", 0),
                "CashAmount": _row_get(row, "CashAmount", ""),
                "Pnl": _row_get(row, "Pnl", 0),
                "Warning": _row_get(row, "Warning", ""),
                "CanMode": _row_get(row, "CanMode", ""),
                "CanType": _row_get(row, "CanType", ""),
            }
        )
    return normalized


def _year_bounds(year: int) -> tuple[str, str]:
    return f"{year}0101", f"{year}1231"


def _query_bounds(parsed: dict[str, Any]) -> tuple[str, str]:
    year = parsed.get("year")
    start = str(parsed.get("period_start") or "").strip()
    end = str(parsed.get("period_end") or "").strip()
    if not end:
        end = _year_bounds(int(year or datetime.now().year))[1]
    if not start:
        start = _year_bounds(int(year))[0] if year else "19000101"
    return start, end


def _effective_year(parsed: dict[str, Any]) -> int:
    year = parsed.get("year")
    if year:
        return int(year)
    end = str(parsed.get("period_end") or "").strip()
    if len(end) >= 4 and end[:4].isdigit():
        return int(end[:4])
    return datetime.now().year


def _effective_period_start(parsed: dict[str, Any]) -> str | None:
    start = str(parsed.get("period_start") or "").strip()
    if start:
        return start
    year = parsed.get("year")
    if year:
        return f"{int(year)}0101"
    return None


def _parse_as400_date(value: Any) -> date | None:
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y%m%d", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass
    return None


def _num(value: Any, default: float = 0.0) -> float:
    if value in (None, ""):
        return default
    try:
        return float(str(value).strip().replace(",", ""))
    except Exception:
        return default


def _next_weekday(value: date, days: int) -> date:
    out = value
    remaining = days
    while remaining > 0:
        out += timedelta(days=1)
        if out.weekday() < 5:
            remaining -= 1
    return out


def _date_key(value: Any) -> str:
    parsed = _parse_as400_date(value)
    return parsed.strftime("%Y%m%d") if parsed else ""


def _build_realized_pnl_sql(parsed: dict[str, Any]) -> tuple[str, list[Any]]:
    start, end = _query_bounds(parsed)
    customer_id = str(parsed.get("customer_id") or "").strip().upper()
    security_code = str(parsed.get("security_code") or "").strip().upper()
    where = ["a.DUEDATE >= ?", "a.DUEDATE <= ?", "p.TXTYPE = 'ASO'"]
    params: list[Any] = [start, end]
    if customer_id:
        where.append("p.CUSID = ?")
        params.append(customer_id)
    if security_code:
        where.append("p.CBCODE = ?")
        params.append(security_code)
    sql = f"""
        SELECT
            MAX(c.CUSNAME) AS CUSNAME,
            p.CUSID AS CUSID,
            SUM(CASE WHEN COALESCE(a.CANMODE, '') <> '2' THEN COALESCE(a.DIFAMT, 0) ELSE 0 END) AS RealizedPnl
        FROM FSPFLIB.ASSURR a
        JOIN FSPFLIB.ASPROD p
            ON a.PRDID = p.PRDID
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON p.CUSID = c.CUSID
        WHERE {" AND ".join(where)}
        GROUP BY p.CUSID
    """
    return sql, params


def _build_unrealized_rows_sql(parsed: dict[str, Any]) -> tuple[str, list[Any]]:
    _, end = _query_bounds(parsed)
    customer_id = str(parsed.get("customer_id") or "").strip().upper()
    security_code = str(parsed.get("security_code") or "").strip().upper()
    where = ["a.TXTYPE = 'ASO'", "a.OPTBS = 'S'", "a.TRDATE <= ?", "a.CBTQTY <> 0"]
    params: list[Any] = [end]
    if customer_id:
        where.append("a.CUSID = ?")
        params.append(customer_id)
    if security_code:
        where.append("a.CBCODE = ?")
        params.append(security_code)
    sql = f"""
        SELECT
            MAX(c.CUSNAME) AS CUSNAME,
            a.CUSID AS CUSID,
            a.CBCODE AS CBCODE,
            a.PRDID AS PRDID,
            a.PRDID AS OriginalSeqNo,
            a.TRDATE AS TRDATE,
            MAX(b.BDE015) AS SecurityName,
            a.CBTQTY AS CBTQTY,
            a.STORQTY AS STORQTY,
            a.CBTCOST AS CBTCOST,
            a.PERRATE AS PERRATE
        FROM FSPFLIB.ASPROD a
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON a.CUSID = c.CUSID
        LEFT JOIN FSPFLIB.ASBDEM b
            ON a.CBCODE = SUBSTR(b.BDE010, 1, 6)
        WHERE {" AND ".join(where)}
        GROUP BY a.CUSID, a.CBCODE, a.PRDID, a.TRDATE, a.CBTQTY, a.STORQTY, a.CBTCOST, a.PERRATE
    """
    return sql, params


def _build_unrealized_sales_sql(parsed: dict[str, Any]) -> tuple[str, list[Any]]:
    _, end = _query_bounds(parsed)
    customer_id = str(parsed.get("customer_id") or "").strip().upper()
    security_code = str(parsed.get("security_code") or "").strip().upper()
    where = ["p.TXTYPE = 'ASO'", "p.OPTBS = 'S'", "p.TRDATE <= ?", "a.DUEDATE <= ?"]
    params: list[Any] = [end, end]
    if customer_id:
        where.append("p.CUSID = ?")
        params.append(customer_id)
    if security_code:
        where.append("p.CBCODE = ?")
        params.append(security_code)
    sql = f"""
        SELECT
            p.CUSID AS CUSID,
            p.CBCODE AS CBCODE,
            a.PRDID AS PRDID,
            a.SEQNO AS SeqNo,
            a.DUEDATE AS DUEDATE,
            a.DEUQTY AS DEUQTY,
            a.CANMODE AS CANMODE
        FROM FSPFLIB.ASSURR a
        JOIN FSPFLIB.ASPROD p
            ON a.PRDID = p.PRDID
        WHERE {" AND ".join(where)}
        ORDER BY a.PRDID, a.DUEDATE, a.SEQNO
    """
    return sql, params


def _build_physical_rows_sql(parsed: dict[str, Any]) -> tuple[str, list[Any]]:
    start, end = _query_bounds(parsed)
    customer_id = str(parsed.get("customer_id") or "").strip().upper()
    security_code = str(parsed.get("security_code") or "").strip().upper()
    where = ["a.DUEDATE >= ?", "a.DUEDATE <= ?", "a.CANMODE = '2'", "p.TXTYPE = 'ASO'"]
    params: list[Any] = [start, end]
    if customer_id:
        where.append("p.CUSID = ?")
        params.append(customer_id)
    if security_code:
        where.append("p.CBCODE = ?")
        params.append(security_code)
    sql = f"""
        SELECT
            MAX(c.CUSNAME) AS CUSNAME,
            p.CUSID AS CUSID,
            p.CBCODE AS CBCODE,
            a.DUEDATE AS DUEDATE,
            a.DUEPAYDT AS DUEPAYDT,
            a.SEQNO AS SeqNo,
            a.PRDID AS OriginalSeqNo,
            MAX(b.BDE015) AS SecurityName,
            p.TRDATE AS TRDATE,
            a.DEUQTY AS DEUQTY,
            a.CANRATE AS CANRATE
        FROM FSPFLIB.ASSURR a
        JOIN FSPFLIB.ASPROD p
            ON a.PRDID = p.PRDID
        LEFT JOIN FSPFLIB.FSPCS0M c
            ON p.CUSID = c.CUSID
        LEFT JOIN FSPFLIB.ASBDEM b
            ON p.CBCODE = SUBSTR(b.BDE010, 1, 6)
        WHERE {" AND ".join(where)}
        GROUP BY p.CUSID, p.CBCODE, a.DUEDATE, a.DUEPAYDT, a.SEQNO, a.PRDID, p.TRDATE, a.DEUQTY, a.CANRATE
    """
    return sql, params


def _unrealized_sale_key(row: dict[str, Any]) -> str:
    return str(_row_get(row, "PRDID", _row_get(row, "OriginalSeqNo", "")) or "").strip().upper()


def _group_unrealized_sales(sale_rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in sale_rows:
        key = _unrealized_sale_key(row)
        if not key:
            continue
        grouped.setdefault(key, []).append(row)
    for rows in grouped.values():
        rows.sort(key=lambda r: (str(_row_get(r, "DUEDATE", "")), str(_row_get(r, "SeqNo", ""))))
    return grouped


def _fetch_cmoney_cb_window_price(px: PCAX, code: str, begin: str, end: str, *, pick: str) -> dict[str, Any] | None:
    try:
        df = px.Sil_Data("可轉公司債收盤", "D", code, begin, end, colist="日期,代號,名稱,收盤價", isst="N")
    except Exception:
        return None
    to_dict = getattr(df, "to_dict", None)
    if not callable(to_dict):
        return None
    records = to_dict("records")  # type: ignore[misc]
    if not isinstance(records, list):
        return None
    candidates: list[tuple[str, float]] = []
    for raw in records:
        date_key = str(raw.get("日期") or "").strip()
        row_code = str(raw.get("代號") or "").strip().upper()
        close = _num(raw.get("收盤價"), default=float("nan"))
        if row_code == code and begin <= date_key <= end and close == close:
            candidates.append((date_key, close))
    if not candidates:
        return None
    date_key, close = min(candidates, key=lambda x: x[0]) if pick == "first" else max(candidates, key=lambda x: x[0])
    return {"date": date_key, "close": close}


def _chunks(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _fetch_cmoney_cb_prices_batch(px: PCAX, codes: list[str], begin: str, end: str) -> list[dict[str, Any]]:
    clean_codes = sorted({str(code or "").strip().upper() for code in codes if str(code or "").strip()})
    if not clean_codes:
        return []
    rows: list[dict[str, Any]] = []
    for chunk in _chunks(clean_codes, 80):
        ps = "(" + ",".join(f"'{code}'" for code in chunk) + ")"
        try:
            df = px.Pal_Data("可轉公司債收盤", "D", begin, end, colist="日期,代號,名稱,收盤價", isst="N", ps=ps)
        except Exception:
            continue
        to_dict = getattr(df, "to_dict", None)
        if not callable(to_dict):
            continue
        records = to_dict("records")  # type: ignore[misc]
        if isinstance(records, list):
            rows.extend(records)
    return rows


def _index_cb_close_records(records: list[dict[str, Any]]) -> dict[str, list[tuple[str, float]]]:
    by_code: dict[str, list[tuple[str, float]]] = {}
    for raw in records:
        code = str(raw.get("代號") or "").strip().upper()
        date_key = str(raw.get("日期") or "").strip()
        close = _num(raw.get("收盤價"), default=float("nan"))
        if code and date_key and close == close:
            by_code.setdefault(code, []).append((date_key, close))
    for values in by_code.values():
        values.sort(key=lambda x: x[0])
    return by_code


def _first_close_on_or_after(index: dict[str, list[tuple[str, float]]], code: str, begin: str, end: str) -> dict[str, Any] | None:
    for date_key, close in index.get(code, []):
        if begin <= date_key <= end:
            return {"date": date_key, "close": close}
    return None


def _last_close_on_or_before(index: dict[str, list[tuple[str, float]]], code: str, begin: str, end: str) -> dict[str, Any] | None:
    for date_key, close in reversed(index.get(code, [])):
        if begin <= date_key <= end:
            return {"date": date_key, "close": close}
    return None


def _month_bounds(value: date) -> tuple[str, str]:
    first = value.replace(day=1)
    if value.month == 12:
        next_month = date(value.year + 1, 1, 1)
    else:
        next_month = date(value.year, value.month + 1, 1)
    last = next_month - timedelta(days=1)
    return first.strftime("%Y%m%d"), last.strftime("%Y%m%d")


def _fetch_unrealized_price_map(rows: list[dict[str, Any]], year: int, *, period_start: str | None = None, period_end: str | None = None) -> dict[tuple[str, str], dict[str, Any]]:
    if not rows:
        return {}
    parsed_start = _parse_as400_date(period_start) if period_start else None
    year_start = parsed_start or date(year, 1, 1)
    parsed_end = _parse_as400_date(period_end) if period_end else None
    year_end = parsed_end or date(year, 12, 31)
    requests: dict[tuple[str, str], tuple[str, str]] = {}
    codes: set[str] = set()
    monthly_codes: dict[tuple[str, str], set[str]] = {}
    for row in rows:
        code = str(_row_get(row, "CBCODE", "") or "").strip().upper()
        if not code:
            continue
        codes.add(code)
        trade_date = _parse_as400_date(_row_get(row, "TRDATE")) or year_start
        start_date = max(trade_date, year_start)
        month_begin, month_end = _month_bounds(start_date)
        start_key = start_date.strftime("%Y%m%d")
        requests[(code, start_key)] = (month_begin, month_end)
        monthly_codes.setdefault((month_begin, month_end), set()).add(code)

    px = PCAX(CMONEY_ADOX_IP)
    out: dict[tuple[str, str], dict[str, Any]] = {}

    start_month_begin, start_month_end = _month_bounds(year_start)
    start_index = _index_cb_close_records(_fetch_cmoney_cb_prices_batch(px, list(codes), start_month_begin, start_month_end))
    end_begin, end_window = _month_bounds(year_end)
    end_index = _index_cb_close_records(_fetch_cmoney_cb_prices_batch(px, list(codes), end_begin, year_end.strftime("%Y%m%d")))
    for code in codes:
        end_price = _last_close_on_or_before(end_index, code, end_begin, year_end.strftime("%Y%m%d"))
        if end_price:
            out[(code, "end")] = end_price

    month_indexes: dict[tuple[str, str], dict[str, list[tuple[str, float]]]] = {}
    for window, window_codes in monthly_codes.items():
        begin, end = window
        if begin == start_month_begin and end == start_month_end:
            month_indexes[window] = start_index
        else:
            month_indexes[window] = _index_cb_close_records(_fetch_cmoney_cb_prices_batch(px, list(window_codes), begin, end))

    for (code, start_key), (begin, end) in requests.items():
        index = month_indexes.get((begin, end), {})
        start_price = _first_close_on_or_after(index, code, start_key, end)
        if start_price:
            out[(code, start_key)] = start_price
    return out


def _unrealized_contract_components(
    row: dict[str, Any],
    sales: list[dict[str, Any]],
    price_map: dict[tuple[str, str], dict[str, Any]],
    year: int,
    period_start: str | None = None,
    period_end: str | None = None,
) -> dict[str, Any]:
    year_start = _parse_as400_date(period_start) or date(year, 1, 1)
    year_end = _parse_as400_date(period_end) or date(year, 12, 31)
    code = str(_row_get(row, "CBCODE", "") or "").strip().upper()
    trade_date = _parse_as400_date(_row_get(row, "TRDATE")) or year_start
    start_date = max(trade_date, year_start)
    start_key = start_date.strftime("%Y%m%d")
    prdid = str(_row_get(row, "PRDID", _row_get(row, "OriginalSeqNo", "")) or "").strip().upper()
    original_qty = _num(_row_get(row, "CBTQTY"))
    rate = _num(_row_get(row, "PERRATE"))
    warning_parts: list[str] = []

    sales_before_start = sum(_num(_row_get(s, "DEUQTY")) for s in sales if (_parse_as400_date(_row_get(s, "DUEDATE")) or year_end) < year_start)
    sales_to_end = sum(_num(_row_get(s, "DEUQTY")) for s in sales if (_parse_as400_date(_row_get(s, "DUEDATE")) or year_end) <= year_end)
    starting_qty = original_qty - sales_before_start
    current_qty = starting_qty
    ending_qty = original_qty - sales_to_end
    if starting_qty <= 0:
        return {
            "included": False,
            "pnl": 0,
            "price_pnl": 0,
            "interest": 0,
            "ending_qty": ending_qty,
            "warning": "",
        }
    if ending_qty < 0:
        warning_parts.append(f"負庫存異常：PRDID={prdid} ending_qty={ending_qty:g}，請檢查 ASSURR.DEUQTY 是否超過 ASPROD.CBTQTY")

    interest = 0.0
    segment_start = start_date
    for sale in sales:
        due = _parse_as400_date(_row_get(sale, "DUEDATE"))
        if due is None or due < year_start or due > year_end:
            continue
        if due > segment_start and current_qty:
            days = (due - segment_start).days
            interest += 100000 * current_qty * (rate / 100) * days / 365
        current_qty -= _num(_row_get(sale, "DEUQTY"))
        segment_start = max(segment_start, due)
    if segment_start <= year_end and current_qty:
        days = (year_end - segment_start).days + 1
        interest += 100000 * current_qty * (rate / 100) * days / 365

    start_price = price_map.get((code, start_key))
    end_price = price_map.get((code, "end"))
    start_basis_meta = start_price
    price_pnl = 0.0
    if ending_qty:
        start_basis = _num(start_price.get("close")) if start_price else 0.0
        if year_start <= trade_date <= year_end:
            start_basis = _num(_row_get(row, "CBTCOST"))
            start_basis_meta = {"date": start_key, "close": start_basis, "source": "ASPROD.CBTCOST"}
        if (trade_date < year_start and not start_price) or not end_price or (year_start <= trade_date <= year_end and not start_basis):
            warning_parts.append(f"歷史CB收盤價查不到：{code} start={start_key} end={year_end.strftime('%Y%m%d')}，疑似 CMoney 查詢表或查詢方式錯誤；該 PRDID 未納入未實現損益")
            if year_start <= trade_date <= year_end and not start_basis:
                warning_parts.append(f"ASPROD.CBTCOST 缺失或為 0：PRDID={prdid}，區間內買進契約無法計算起始成本")
            return {
                "included": False,
                "pnl": 0,
                "price_pnl": 0,
                "interest": int(round(interest)),
                "ending_qty": ending_qty,
                "warning": "；".join(warning_parts),
            }
        price_pnl = (_num(end_price.get("close")) - start_basis) * 1000 * ending_qty
    pnl = int(round(price_pnl - interest))
    return {
        "included": bool(pnl or ending_qty or warning_parts),
        "pnl": pnl,
        "price_pnl": int(round(price_pnl)),
        "interest": int(round(interest)),
        "ending_qty": ending_qty,
        "warning": "；".join(warning_parts),
        "start_price": start_basis_meta,
        "end_price": end_price,
    }


def _compute_unrealized_pnl(
    rows: list[dict[str, Any]],
    sale_rows: list[dict[str, Any]],
    price_map: dict[tuple[str, str], dict[str, Any]],
    *,
    year: int,
    period_start: str | None = None,
    period_end: str | None = None,
) -> dict[str, int]:
    totals: dict[str, int] = {}
    sales_by_prdid = _group_unrealized_sales(sale_rows)
    for row in rows:
        cusid = str(_row_get(row, "CUSID", "")).strip().upper()
        prdid = str(_row_get(row, "PRDID", _row_get(row, "OriginalSeqNo", "")) or "").strip().upper()
        if not cusid or not prdid:
            continue
        comp = _unrealized_contract_components(row, sales_by_prdid.get(prdid, []), price_map, year, period_start=period_start, period_end=period_end)
        if not comp.get("included"):
            continue
        totals[cusid] = totals.get(cusid, 0) + int(comp.get("pnl") or 0)
    return totals


def _compute_unrealized_detail_rows(
    rows: list[dict[str, Any]],
    sale_rows: list[dict[str, Any]],
    price_map: dict[tuple[str, str], dict[str, Any]],
    *,
    year: int,
    period_start: str | None = None,
    period_end: str | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    sales_by_prdid = _group_unrealized_sales(sale_rows)
    for row in rows:
        cusid = str(_row_get(row, "CUSID", "")).strip().upper()
        code = str(_row_get(row, "CBCODE", "")).strip().upper()
        prdid = str(_row_get(row, "PRDID", _row_get(row, "OriginalSeqNo", "")) or "").strip().upper()
        comp = _unrealized_contract_components(row, sales_by_prdid.get(prdid, []), price_map, year, period_start=period_start, period_end=period_end)
        if not comp.get("included") and not comp.get("warning"):
            continue
        out.append(
            {
                "Type": "未實現",
                "TradeDate": _row_get(row, "TRDATE", ""),
                "SettleDate": "",
                "SeqNo": "",
                "OriginalSeqNo": prdid,
                "SecurityCode": code,
                "SecurityName": _row_get(row, "SecurityName", ""),
                "Qty": comp.get("ending_qty", 0),
                "CashAmount": "",
                "Pnl": comp.get("pnl", 0),
                "Warning": comp.get("warning", ""),
                "CanMode": "",
                "CanType": "",
            }
        )
    return _normalize_pnl_detail_rows(out)


def _physical_line_pnl(row: dict[str, Any], cb_info: dict[str, dict[str, Any]], stock_close: dict[tuple[str, str], float]) -> int | None:
    code = str(_row_get(row, "CBCODE", "")).strip().upper()
    due_key = _date_key(_row_get(row, "DUEDATE"))
    info = cb_info.get(code) or {}
    underlying = str(info.get("underlying_code") or "").strip().upper()
    conversion_price = _num(info.get("conversion_price"))
    close = stock_close.get((underlying, due_key))
    due_pay_date = _parse_as400_date(_row_get(row, "DUEPAYDT"))
    trade_date = _parse_as400_date(_row_get(row, "TRDATE"))
    qty = _num(_row_get(row, "DEUQTY"))
    if not underlying or not due_key or not conversion_price or close is None or due_pay_date is None or trade_date is None:
        return None
    years = max(0.0, (due_pay_date - trade_date).days / 365)
    estimated_sale = qty * 100 / conversion_price * 1000 * float(close)
    cost = 100000 * qty + 100000 * qty * (_num(_row_get(row, "CANRATE")) / 100) * years
    return int(round(estimated_sale - cost, 0))


def _compute_physical_pnl(
    rows: list[dict[str, Any]],
    cb_info: dict[str, dict[str, Any]],
    stock_close: dict[tuple[str, str], float],
) -> dict[str, int]:
    totals: dict[str, float] = {}
    for row in rows:
        cusid = str(_row_get(row, "CUSID", "")).strip().upper()
        pnl = _physical_line_pnl(row, cb_info, stock_close)
        if not cusid or pnl is None:
            continue
        totals[cusid] = totals.get(cusid, 0.0) + pnl
    return {cusid: int(round(value)) for cusid, value in totals.items()}


def _compute_physical_detail_rows(
    rows: list[dict[str, Any]],
    cb_info: dict[str, dict[str, Any]],
    stock_close: dict[tuple[str, str], float],
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        pnl = _physical_line_pnl(row, cb_info, stock_close)
        if pnl is None:
            continue
        out.append(
            {
                "Type": "實物履約",
                "TradeDate": _row_get(row, "DUEDATE", ""),
                "SettleDate": _row_get(row, "DUEPAYDT", ""),
                "SeqNo": _row_get(row, "SeqNo", ""),
                "OriginalSeqNo": _row_get(row, "OriginalSeqNo", ""),
                "SecurityCode": _row_get(row, "CBCODE", ""),
                "SecurityName": _row_get(row, "SecurityName", ""),
                "Qty": _row_get(row, "DEUQTY", 0),
                "CashAmount": "",
                "Pnl": pnl,
                "CanMode": "2",
                "CanType": "",
            }
        )
    return _normalize_pnl_detail_rows(out)


def _fetch_cmoney_cb_close_map(codes: list[str], *, today: date | None = None) -> dict[str, float]:
    clean_codes = sorted({str(c or "").strip().upper() for c in codes if str(c or "").strip()})
    if not clean_codes:
        return {}
    today = today or datetime.now().date()
    px = PCAX(CMONEY_ADOX_IP)
    wanted = set(clean_codes)
    for offset in range(0, 14):
        query_date = (today - timedelta(days=offset)).strftime("%Y%m%d")
        try:
            df = px.Mul_Data("可轉公司債收盤", "D", query_date, colist="日期,代號,名稱,收盤價", isst="N")
        except Exception:
            continue
        if not hasattr(df, "to_dict"):
            continue
        out: dict[str, float] = {}
        for row in df.to_dict("records"):
            code = str(row.get("代號") or "").strip().upper()
            if code in wanted:
                close = _num(row.get("收盤價"), default=float("nan"))
                if close == close:
                    out[code] = close
        if out:
            return out
    return {}


def _fetch_cb_info_for_physical(codes: list[str], due_dates: dict[str, str]) -> dict[str, dict[str, Any]]:
    clean_codes = sorted({str(c or "").strip().upper() for c in codes if str(c or "").strip()})
    if not clean_codes:
        return {}
    placeholders = ",".join("?" for _ in clean_codes)
    with db_linebot.connect() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT [代號] AS SecurityCode,
                   [轉換標的代碼] AS UnderlyingCode,
                   [轉換價格(元)] AS ConversionPrice,
                   [轉換價格生效日期] AS EffectiveDate
            FROM dbo.CB_Info
            WHERE [代號] IN ({placeholders}) OR CodeKey IN ({placeholders})
            """,
            tuple(clean_codes + clean_codes),
        )
        rows = db_linebot.rows_as_dicts(cur)
    selected: dict[str, tuple[date, dict[str, Any]]] = {}
    for row in rows:
        code = str(row.get("SecurityCode") or "").strip().upper()
        due = _parse_as400_date(due_dates.get(code))
        eff = _parse_as400_date(row.get("EffectiveDate"))
        conv = _num(row.get("ConversionPrice"))
        underlying = str(row.get("UnderlyingCode") or "").strip().upper()
        if not code or due is None or eff is None or eff > due or not conv or not underlying:
            continue
        if code not in selected or eff > selected[code][0]:
            selected[code] = (eff, {"underlying_code": underlying, "conversion_price": conv, "effective_date": eff.isoformat()})
    return {code: item for code, (_, item) in selected.items()}


def _fetch_stock_close_map(pairs: set[tuple[str, str]]) -> dict[tuple[str, str], float]:
    if not pairs:
        return {}
    px = PCAX(CMONEY_ADOX_IP)
    out: dict[tuple[str, str], float] = {}
    for underlying, due_key in sorted(pairs):
        if not underlying or not due_key:
            continue
        due = _parse_as400_date(due_key)
        if due is None:
            continue
        begin = (due - timedelta(days=10)).strftime("%Y%m%d")
        try:
            df = px.Sil_Data("日收盤表排行", "D", underlying, begin, due_key, colist="日期,股票代號,股票名稱,收盤價", isst="Y")
        except Exception:
            continue
        if not hasattr(df, "to_dict"):
            continue
        best: tuple[str, float] | None = None
        for row in df.to_dict("records"):
            date_key = str(row.get("日期") or "").strip()
            close = _num(row.get("收盤價"), default=float("nan"))
            if date_key <= due_key and close == close and (best is None or date_key > best[0]):
                best = (date_key, close)
        if best:
            out[(underlying, due_key)] = best[1]
    return out


def _merge_summary_components(
    realized_rows: list[dict[str, Any]],
    unrealized_rows: list[dict[str, Any]],
    unrealized: dict[str, int],
    physical_rows: list[dict[str, Any]],
    physical: dict[str, int],
    parsed: dict[str, Any],
) -> list[dict[str, Any]]:
    by_cusid: dict[str, dict[str, Any]] = {}
    names: dict[str, str] = {}
    for source_rows in (realized_rows, unrealized_rows, physical_rows):
        for row in source_rows:
            cusid = str(_row_get(row, "CUSID", "")).strip().upper()
            name = str(_row_get(row, "CUSNAME", "") or "").strip()
            if cusid and name and cusid not in names:
                names[cusid] = name
    for row in realized_rows:
        cusid = str(_row_get(row, "CUSID", "")).strip().upper()
        if not cusid:
            continue
        by_cusid[cusid] = {
            "CUSNAME": names.get(cusid, _row_get(row, "CUSNAME", "")),
            "CUSID": cusid,
            "RealizedPnl": _row_get(row, "RealizedPnl", 0),
            "UnrealizedPnl": 0,
            "PhysicalPnl": 0,
            "TotalPnl": 0,
        }
    for source, field in ((unrealized, "UnrealizedPnl"), (physical, "PhysicalPnl")):
        for cusid, value in source.items():
            row = by_cusid.setdefault(
                cusid,
                {"CUSNAME": names.get(cusid, ""), "CUSID": cusid, "RealizedPnl": 0, "UnrealizedPnl": 0, "PhysicalPnl": 0, "TotalPnl": 0},
            )
            if not row.get("CUSNAME") and names.get(cusid):
                row["CUSNAME"] = names[cusid]
            row[field] = value
    for row in by_cusid.values():
        row["TotalPnl"] = int(_num(row.get("RealizedPnl")) + _num(row.get("UnrealizedPnl")) + _num(row.get("PhysicalPnl")))
    metric_field = {
        "realized_pnl": "RealizedPnl",
        "unrealized_pnl": "UnrealizedPnl",
        "physical_pnl": "PhysicalPnl",
        "total_pnl": "TotalPnl",
    }.get(str(parsed.get("metric") or "total_pnl"), "TotalPnl")
    rows = _normalize_pnl_summary_rows(list(by_cusid.values()))
    pnl_sign = str(parsed.get("pnl_sign") or "all").lower()
    if pnl_sign == "loss":
        rows = [row for row in rows if _num(row.get(metric_field)) < 0]
    elif pnl_sign == "profit":
        rows = [row for row in rows if _num(row.get(metric_field)) > 0]
    reverse = str(parsed.get("ranking") or "desc").lower() != "asc"
    limit = max(1, min(500, int(parsed.get("limit") or 10)))
    return sorted(rows, key=lambda r: _num(r.get(metric_field)), reverse=reverse)[:limit]


def _fetch_pnl_summary(parsed: dict[str, Any]) -> list[dict[str, Any]]:
    """Fetch customer-level PnL summary from AS400 + CMoney-backed sources."""
    year = _effective_year(parsed)
    metric = str(parsed.get("metric") or "total_pnl")
    needs_realized = metric in {"total_pnl", "realized_pnl"}
    needs_unrealized = metric in {"total_pnl", "unrealized_pnl"} and str(parsed.get("time_scope") or "") != "historical_to_date"
    needs_physical = metric in {"total_pnl", "physical_pnl"}
    with db_as400.connect() as conn:
        cur = conn.cursor()
        if needs_realized:
            sql, params = _build_realized_pnl_sql(parsed)
            cur.execute(sql, tuple(params))
            realized_rows = _rows_as_dicts(cur)
        else:
            realized_rows = []
        if needs_unrealized:
            sql, params = _build_unrealized_rows_sql(parsed)
            cur.execute(sql, tuple(params))
            unrealized_rows = _rows_as_dicts(cur)
            sql, params = _build_unrealized_sales_sql(parsed)
            cur.execute(sql, tuple(params))
            unrealized_sale_rows = _rows_as_dicts(cur)
        else:
            unrealized_rows = []
            unrealized_sale_rows = []
        if needs_physical:
            sql, params = _build_physical_rows_sql(parsed)
            cur.execute(sql, tuple(params))
            physical_rows = _rows_as_dicts(cur)
        else:
            physical_rows = []

    if needs_unrealized:
        period_start = _effective_period_start(parsed)
        price_map = _fetch_unrealized_price_map(unrealized_rows, year, period_start=period_start, period_end=parsed.get("period_end"))
        unrealized = _compute_unrealized_pnl(unrealized_rows, unrealized_sale_rows, price_map, year=year, period_start=period_start, period_end=parsed.get("period_end"))
    else:
        unrealized = {}

    due_dates: dict[str, str] = {}
    if needs_physical:
        for row in physical_rows:
            code = str(_row_get(row, "CBCODE", "")).strip().upper()
            due = _date_key(_row_get(row, "DUEDATE"))
            if code and due and (code not in due_dates or due > due_dates[code]):
                due_dates[code] = due
        cb_info = _fetch_cb_info_for_physical(list(due_dates), due_dates)
        pairs = {
            (str((cb_info.get(str(_row_get(row, "CBCODE", "")).strip().upper()) or {}).get("underlying_code") or "").strip().upper(), _date_key(_row_get(row, "DUEDATE")))
            for row in physical_rows
        }
        stock_close = _fetch_stock_close_map({pair for pair in pairs if pair[0] and pair[1]})
        physical = _compute_physical_pnl(physical_rows, cb_info, stock_close)
    else:
        physical = {}
    return _merge_summary_components(realized_rows, unrealized_rows, unrealized, physical_rows, physical, parsed)


def _fetch_pnl_detail(cusid: str, year: int | None = None, security_code: str = "", period_start: str | None = None, period_end: str | None = None, time_scope: str = "year", metric: str = "total_pnl") -> list[dict[str, Any]]:
    parsed = {"year": int(year) if year else None, "period_start": period_start, "period_end": period_end, "time_scope": time_scope, "metric": metric, "customer_id": str(cusid).strip().upper(), "security_code": str(security_code or "").strip().upper()}
    start, end = _query_bounds(parsed)
    where = ["p.CUSID = ?", "a.DUEDATE >= ?", "a.DUEDATE <= ?", "p.TXTYPE = 'ASO'", "COALESCE(a.CANMODE, '') <> '2'"]
    params: list[Any] = [parsed["customer_id"], start, end]
    if parsed["security_code"]:
        where.append("p.CBCODE = ?")
        params.append(parsed["security_code"])
    realized_sql = f"""
        SELECT
            '已實現' AS Type,
            a.DUEDATE AS TradeDate,
            a.DUEPAYDT AS SettleDate,
            a.SEQNO AS SeqNo,
            a.PRDID AS OriginalSeqNo,
            p.CBCODE AS SecurityCode,
            MAX(b.BDE015) AS SecurityName,
            a.DEUQTY AS Qty,
            a.SETTTOT AS CashAmount,
            COALESCE(a.DIFAMT, 0) AS Pnl,
            a.CANMODE AS CanMode,
            a.CANTYPE AS CanType
        FROM FSPFLIB.ASSURR a
        JOIN FSPFLIB.ASPROD p
            ON a.PRDID = p.PRDID
        LEFT JOIN FSPFLIB.ASBDEM b
            ON p.CBCODE = SUBSTR(b.BDE010, 1, 6)
        WHERE {" AND ".join(where)}
        GROUP BY a.DUEDATE, a.DUEPAYDT, a.SEQNO, a.PRDID, p.CBCODE, a.DEUQTY, a.SETTTOT, a.DIFAMT, a.CANMODE, a.CANTYPE
        ORDER BY a.DUEDATE, a.SEQNO
    """
    needs_realized = metric in {"total_pnl", "realized_pnl"}
    needs_unrealized = metric in {"total_pnl", "unrealized_pnl"} and str(time_scope or "") != "historical_to_date"
    needs_physical = metric in {"total_pnl", "physical_pnl"}
    with db_as400.connect() as conn:
        cur = conn.cursor()
        if needs_realized:
            cur.execute(realized_sql, tuple(params))
            realized_rows = _normalize_pnl_detail_rows(_rows_as_dicts(cur))
        else:
            realized_rows = []
        if needs_unrealized:
            sql, sql_params = _build_unrealized_rows_sql(parsed)
            cur.execute(sql, tuple(sql_params))
            unrealized_source_rows = _rows_as_dicts(cur)
            sql, sql_params = _build_unrealized_sales_sql(parsed)
            cur.execute(sql, tuple(sql_params))
            unrealized_sale_rows = _rows_as_dicts(cur)
        else:
            unrealized_source_rows = []
            unrealized_sale_rows = []
        if needs_physical:
            sql, sql_params = _build_physical_rows_sql(parsed)
            cur.execute(sql, tuple(sql_params))
            physical_source_rows = _rows_as_dicts(cur)
        else:
            physical_source_rows = []

    effective_year = _effective_year(parsed)
    if needs_unrealized:
        effective_period_start = _effective_period_start(parsed)
        price_map = _fetch_unrealized_price_map(unrealized_source_rows, effective_year, period_start=effective_period_start, period_end=period_end)
        unrealized_rows = _compute_unrealized_detail_rows(unrealized_source_rows, unrealized_sale_rows, price_map, year=effective_year, period_start=effective_period_start, period_end=period_end)
    else:
        unrealized_rows = []

    due_dates: dict[str, str] = {}
    for row in physical_source_rows:
        code = str(_row_get(row, "CBCODE", "")).strip().upper()
        due = _date_key(_row_get(row, "DUEDATE"))
        if code and due and (code not in due_dates or due > due_dates[code]):
            due_dates[code] = due
    cb_info = _fetch_cb_info_for_physical(list(due_dates), due_dates)
    pairs = {
        (str((cb_info.get(str(_row_get(row, "CBCODE", "")).strip().upper()) or {}).get("underlying_code") or "").strip().upper(), _date_key(_row_get(row, "DUEDATE")))
        for row in physical_source_rows
    }
    stock_close = _fetch_stock_close_map({pair for pair in pairs if pair[0] and pair[1]})
    physical_rows = _compute_physical_detail_rows(physical_source_rows, cb_info, stock_close)

    return sorted(realized_rows + unrealized_rows + physical_rows, key=lambda r: (str(r.get("TradeDate") or "99999999"), str(r.get("SecurityCode") or "")))


@router.post("/ai")
async def pnl_ai(req: PnlAiReq) -> dict[str, Any]:
    parsed = await parse_pnl_query_ai(req.text)
    notes = [
        "Summary table combines AS400 ASSURR realized PnL, ASPROD unrealized PnL for selected year/YTD ranges, and ASSURR physical-settlement estimate.",
        "AS400 source rows are restricted to original PRDID contracts whose ASPROD.TXTYPE = 'ASO'.",
        "Annual unrealized PnL uses historical CMoney CB closes for contracts already held before the selected year; contracts opened inside the selected year use ASPROD.CBTCOST as start basis. End basis is December last valid historical CB close.",
        "Annual interest cost is segmented by ASSURR.DUEDATE/DEUQTY sell-downs: 100000 * qty * ASPROD.PERRATE / 100 * days / 365. Physical settlement remains on the previous confirmed logic.",
        "Conversion price rule confirmed by operator: latest effective date <= ASSURR.DUEDATE.",
    ]
    try:
        rows = await db_as400.run_blocking(_fetch_pnl_summary, parsed)
        status = "ok"
        error = ""
    except Exception as exc:
        rows = []
        status = "schema_ready_calculation_pending"
        error = f"{exc.__class__.__name__}: {exc}"
        notes.insert(0, "AS400 query failed or is unavailable; returning schema/parser contract only.")
    return {
        "ok": True,
        "status": status,
        "text": req.text,
        "parsed": parsed,
        "columns": PNL_COLUMNS,
        "formula": PNL_FORMULA,
        "rows": rows,
        "error": error,
        "notes": notes,
    }


@router.get("/detail")
async def pnl_detail(
    cusid: str = Query(..., min_length=1),
    year: int | None = Query(default=None, ge=2000, le=2100),
    security_code: str = Query(default=""),
    period_start: str | None = Query(default=None),
    period_end: str | None = Query(default=None),
    time_scope: str = Query(default="year"),
    metric: str = Query(default="total_pnl"),
) -> dict[str, Any]:
    try:
        rows = await db_as400.run_blocking(_fetch_pnl_detail, cusid, year, security_code, period_start, period_end, time_scope, metric)
        return {"ok": True, "rows": rows, "error": ""}
    except Exception as exc:
        return {"ok": False, "rows": [], "error": f"{exc.__class__.__name__}: {exc}"}
