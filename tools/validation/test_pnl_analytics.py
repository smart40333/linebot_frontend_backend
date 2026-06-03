from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from cbas_linebot.core.config import settings
from cbas_linebot.features.analytics import admin as analytics_admin
from cbas_linebot.features.analytics.admin import router as analytics_router
from cbas_linebot.features.analytics.pnl import (
    PNL_OPENAI_MODEL,
    _sanitize_pnl_parse,
    parse_pnl_query,
    parse_pnl_query_ai,
    select_conversion_price,
)


def test_realized_summary_sql_filters_original_prdid_to_aso():
    sql, params = analytics_admin._build_realized_pnl_sql(
        {"year": 2026, "ranking": "desc", "limit": 10, "customer_id": "", "security_code": ""}
    )

    assert "JOIN FSPFLIB.ASPROD p" in sql
    assert "a.PRDID = p.PRDID" in sql
    assert "p.CUSID AS CUSID" in sql
    assert "GROUP BY p.CUSID" in sql
    assert "p.TXTYPE = 'ASO'" in sql
    assert "FETCH FIRST" not in sql.upper()
    assert "a.CANMODE" in sql
    assert params == ["20260101", "20261231"]


def test_unrealized_sales_sql_is_not_truncated_for_unfiltered_summary():
    sql, params = analytics_admin._build_unrealized_sales_sql(
        {"year": 2026, "period_start": "20260101", "period_end": "20260603", "customer_id": "", "security_code": ""}
    )

    assert "FETCH FIRST" not in sql.upper()
    assert "GROUP BY" not in sql.upper()
    assert "DISTINCT" not in sql.upper()
    assert "p.CUSID AS CUSID" in sql
    assert "a.SEQNO AS SeqNo" in sql
    assert "ORDER BY a.PRDID, a.DUEDATE, a.SEQNO" in sql
    assert params == ["20260603", "20260603"]


def test_unrealized_pnl_uses_annual_price_change_and_segmented_interest():
    rows = [
        {
            "CUSID": "A123456789",
            "CBCODE": "12345",
            "PRDID": "ASOP22010001",
            "TRDATE": "20210101",
            "CBTQTY": 100,
            "PERRATE": 3.65,
        }
    ]
    sales = [{"CUSID": "A123456789", "PRDID": "ASOP22010001", "DUEDATE": "20220601", "DEUQTY": 40}]
    prices = {
        ("12345", "20220101"): {"date": "20220103", "close": 100},
        ("12345", "end"): {"date": "20221230", "close": 105},
    }

    pnl = analytics_admin._compute_unrealized_pnl(rows, sales, prices, year=2022)

    assert pnl["A123456789"] == 20600


def test_unrealized_sales_are_grouped_by_original_contract_prdid():
    sales = [
        {"CUSID": "A123456789", "PRDID": "ASOP26010001", "SeqNo": "ASCP26040001", "DUEDATE": "20260401", "DEUQTY": 20},
        {"CUSID": "A123456789", "PRDID": "ASOP26010001", "SeqNo": "ASCP26100001", "DUEDATE": "20261001", "DEUQTY": 30},
    ]

    grouped = analytics_admin._group_unrealized_sales(sales)

    assert list(grouped) == ["ASOP26010001"]
    assert len(grouped["ASOP26010001"]) == 2
    assert sum(row["DEUQTY"] for row in grouped["ASOP26010001"]) == 50


def test_unrealized_pnl_sums_multiple_partial_sells_same_prdid():
    rows = [
        {"CUSID": "A123456789", "CBCODE": "12345", "PRDID": "ASOP26010001", "TRDATE": "20260101", "CBTQTY": 100, "CBTCOST": 100, "PERRATE": 0},
    ]
    sales = [
        {"PRDID": "ASOP26010001", "SeqNo": "ASCP26040001", "DUEDATE": "20260401", "DEUQTY": 20},
        {"PRDID": "ASOP26010001", "SeqNo": "ASCP26100001", "DUEDATE": "20261001", "DEUQTY": 30},
    ]
    prices = {("12345", "20260101"): {"close": 100}, ("12345", "end"): {"close": 110}}

    pnl = analytics_admin._compute_unrealized_pnl(rows, sales, prices, year=2026, period_start="20260101", period_end="20261231")

    assert pnl["A123456789"] == 500000


def test_unrealized_summary_and_detail_match_for_multiple_partial_sells_same_prdid():
    rows = [
        {"CUSID": "A123456789", "CBCODE": "12345", "PRDID": "ASOP26010001", "TRDATE": "20260101", "CBTQTY": 100, "CBTCOST": 100, "PERRATE": 3.65},
    ]
    sales = [
        {"PRDID": "ASOP26010001", "SeqNo": "ASCP26040001", "DUEDATE": "20260401", "DEUQTY": 20},
        {"PRDID": "ASOP26010001", "SeqNo": "ASCP26100001", "DUEDATE": "20261001", "DEUQTY": 30},
    ]
    prices = {("12345", "20260101"): {"close": 100}, ("12345", "end"): {"close": 110}}

    summary = analytics_admin._compute_unrealized_pnl(rows, sales, prices, year=2026, period_start="20260101", period_end="20261231")
    detail = analytics_admin._compute_unrealized_detail_rows(rows, sales, prices, year=2026, period_start="20260101", period_end="20261231")

    assert summary["A123456789"] == 217600
    assert len(detail) == 1
    assert detail[0]["OriginalSeqNo"] == "ASOP26010001"
    assert detail[0]["Qty"] == 50
    assert detail[0]["Pnl"] == 217600
    assert sum(row["Pnl"] for row in detail) == summary["A123456789"]


def test_unrealized_contract_range_uses_period_start_not_end_year_start():
    row = {"CUSID": "A123456789", "CBCODE": "12345", "PRDID": "ASOP1", "TRDATE": "20220101", "CBTQTY": 10, "PERRATE": 0}
    prices = {("12345", "20240101"): {"close": 100}, ("12345", "end"): {"close": 120}}

    comp = analytics_admin._unrealized_contract_components(row, [], prices, 2026, period_start="20240101", period_end="20261231")

    assert comp["included"] is True
    assert comp["price_pnl"] == 200000
    assert comp["pnl"] == 200000
    assert comp["warning"] == ""


def test_unrealized_contract_keeps_negative_ending_qty_and_warns():
    row = {"CUSID": "A123456789", "CBCODE": "12345", "PRDID": "ASOP1", "TRDATE": "20210101", "CBTQTY": 10, "PERRATE": 0}
    sales = [{"PRDID": "ASOP1", "DUEDATE": "20220601", "DEUQTY": 20}]
    prices = {("12345", "20220101"): {"close": 100}, ("12345", "end"): {"close": 101}}

    comp = analytics_admin._unrealized_contract_components(row, sales, prices, 2022)

    assert comp["included"] is True
    assert comp["ending_qty"] == -10
    assert comp["pnl"] == -10000
    assert "負庫存異常" in comp["warning"]


def test_unrealized_contract_opened_inside_year_uses_cbtcost_not_month_first_close():
    row = {
        "CUSID": "A123456789",
        "CBCODE": "26034",
        "PRDID": "ASOP22090147",
        "TRDATE": "20220926",
        "CBTQTY": 700,
        "CBTCOST": 105.05,
        "PERRATE": 2.8,
    }
    prices = {
        ("26034", "20220926"): {"date": "20220901", "close": 118.75},
        ("26034", "end"): {"date": "20221230", "close": 107.95},
    }

    comp = analytics_admin._unrealized_contract_components(row, [], prices, 2022)

    assert comp["included"] is True
    assert comp["start_price"] == {"date": "20220926", "close": 105.05, "source": "ASPROD.CBTCOST"}
    assert comp["price_pnl"] == 2030000
    assert comp["interest"] == 520877
    assert comp["pnl"] == 1509123


def test_unrealized_contract_sold_before_year_is_not_shown_or_warned_when_cb_delisted():
    row = {"CUSID": "A123456789", "CBCODE": "99211", "PRDID": "ASOP1", "TRDATE": "20221006", "CBTQTY": 610, "PERRATE": 2.95}
    sales = [{"PRDID": "ASOP1", "DUEDATE": "20250604", "DEUQTY": 610}]

    comp = analytics_admin._unrealized_contract_components(row, sales, {}, 2026)

    assert comp["included"] is False
    assert comp["pnl"] == 0
    assert comp["warning"] == ""


def test_unrealized_contract_fully_sold_inside_year_keeps_interest_without_end_close_warning():
    row = {"CUSID": "A123456789", "CBCODE": "99211", "PRDID": "ASOP1", "TRDATE": "20251001", "CBTQTY": 10, "PERRATE": 3.65}
    sales = [{"PRDID": "ASOP1", "DUEDATE": "20260201", "DEUQTY": 10}]

    comp = analytics_admin._unrealized_contract_components(row, sales, {}, 2026)

    assert comp["included"] is True
    assert comp["ending_qty"] == 0
    assert comp["price_pnl"] == 0
    assert comp["interest"] == 3100
    assert comp["pnl"] == -3100
    assert comp["warning"] == ""


def test_physical_pnl_uses_conversion_price_and_underlying_close():
    rows = [
        {
            "CUSID": "A123456789",
            "CBCODE": "12345",
            "DUEDATE": "20260601",
            "DUEPAYDT": "20260603",
            "TRDATE": "20250603",
            "DEUQTY": 1,
            "CANRATE": 3.65,
        }
    ]
    cb_info = {"12345": {"underlying_code": "2330", "conversion_price": 50}}
    stock_close = {("2330", "20260601"): 100}

    pnl = analytics_admin._compute_physical_pnl(rows, cb_info, stock_close)

    assert pnl["A123456789"] == 96350


def test_select_conversion_price_uses_latest_effective_date_before_due_date():
    rows = [
        {"代號": "12345", "轉換價格(元)": "101.5", "轉換價格生效日期": "2025/12/20"},
        {"代號": "12345", "轉換價格(元)": "99.0", "轉換價格生效日期": "2026/01/15"},
        {"代號": "12345", "轉換價格(元)": "88.0", "轉換價格生效日期": "2026/02/01"},
        {"代號": "99999", "轉換價格(元)": "12.0", "轉換價格生效日期": "2026/01/20"},
    ]

    selected = select_conversion_price(rows, cb_code="12345", due_date="20260131")

    assert selected == {
        "cb_code": "12345",
        "conversion_price": 99.0,
        "effective_date": "2026-01-15",
        "source_table": "可轉公司債基本資料",
        "rule": "latest_effective_date_lte_due_date",
    }


def test_select_conversion_price_returns_none_when_no_effective_row_is_available():
    rows = [
        {"代號": "12345", "轉換價格(元)": "99.0", "轉換價格生效日期": "2026/01/15"},
        {"代號": "99999", "轉換價格(元)": "12.0", "轉換價格生效日期": "2025/01/01"},
    ]

    assert select_conversion_price(rows, cb_code="12345", due_date="20260101") is None


def test_parse_pnl_query_understands_current_year_top_profit_request_as_ytd():
    parsed = parse_pnl_query("2026賺最多的人前10名", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed == {
        "year": 2026,
        "period_start": "20260101",
        "period_end": "20260603",
        "time_scope": "year_to_date",
        "intent": "top_customers",
        "metric": "total_pnl",
        "ranking": "desc",
        "limit": 10,
        "customer_id": None,
        "pnl_sign": "all",
    }


def test_parse_pnl_query_past_year_still_uses_full_calendar_year():
    parsed = parse_pnl_query("2025賺最多的人前10名", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed["year"] == 2025
    assert parsed["period_start"] == "20250101"
    assert parsed["period_end"] == "20251231"
    assert parsed["time_scope"] == "year"


def test_parse_pnl_query_understands_customer_profit_request():
    parsed = parse_pnl_query("A123456789 2026損益", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed["year"] == 2026
    assert parsed["period_start"] == "20260101"
    assert parsed["period_end"] == "20260603"
    assert parsed["time_scope"] == "year_to_date"
    assert parsed["intent"] == "customer_detail"
    assert parsed["customer_id"] == "A123456789"
    assert parsed["metric"] == "total_pnl"


def test_parse_pnl_query_bare_to_date_is_historical_not_current_year():
    parsed = parse_pnl_query("至今誰實物履約的損益最高", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed["year"] is None
    assert parsed["period_start"] is None
    assert parsed["period_end"] == "20260603"
    assert parsed["time_scope"] == "historical_to_date"
    assert parsed["metric"] == "physical_pnl"
    assert parsed["ranking"] == "desc"


def test_parse_pnl_query_year_to_date_uses_year_start_to_today():
    parsed = parse_pnl_query("2025年至今賺最多的人", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed["year"] == 2025
    assert parsed["period_start"] == "20250101"
    assert parsed["period_end"] == "20260603"
    assert parsed["time_scope"] == "year_to_date"


def test_parse_pnl_query_explicit_year_range_is_not_historical_to_date():
    parsed = parse_pnl_query("2024~2026，誰賺最多?")

    assert parsed["year"] is None
    assert parsed["period_start"] == "20240101"
    assert parsed["period_end"] == "20261231"
    assert parsed["time_scope"] == "range"
    assert parsed["metric"] == "total_pnl"
    assert parsed["ranking"] == "desc"


def test_parse_pnl_query_year_after_loss_customer_list_uses_start_to_today_and_loss_filter():
    parsed = parse_pnl_query("2025年後，有哪些客戶是虧損的", default_today=__import__('datetime').date(2026, 6, 3))

    assert parsed["year"] is None
    assert parsed["period_start"] == "20250101"
    assert parsed["period_end"] == "20260603"
    assert parsed["time_scope"] == "range"
    assert parsed["metric"] == "total_pnl"
    assert parsed["ranking"] == "asc"
    assert parsed["limit"] == 500
    assert parsed["pnl_sign"] == "loss"


def test_merge_summary_components_filters_loss_customers_when_requested():
    rows = analytics_admin._merge_summary_components(
        realized_rows=[
            {"CUSID": "A123456789", "CUSNAME": "虧損客戶", "RealizedPnl": -100},
            {"CUSID": "B123456789", "CUSNAME": "獲利客戶", "RealizedPnl": 200},
        ],
        unrealized_rows=[],
        unrealized={},
        physical_rows=[],
        physical={},
        parsed={"metric": "total_pnl", "ranking": "asc", "limit": 500, "pnl_sign": "loss"},
    )

    assert rows == [
        {"CUSNAME": "虧損客戶", "CUSID": "A123456789", "RealizedPnl": -100, "UnrealizedPnl": 0, "PhysicalPnl": 0, "TotalPnl": -100}
    ]


def test_sanitize_pnl_parse_forces_raw_year_range_and_total_metric_when_openai_overselects_physical():
    parsed = _sanitize_pnl_parse(
        {
            "year": None,
            "period_start": None,
            "period_end": "20260603",
            "time_scope": "historical_to_date",
            "intent": "top_customers",
            "metric": "physical_pnl",
            "ranking": "desc",
            "limit": 1,
            "customer_id": None,
            "security_code": None,
            "confidence": 0.8,
        },
        raw_text="2024~2026，誰賺最多?",
    )

    assert parsed["year"] is None
    assert parsed["period_start"] == "20240101"
    assert parsed["period_end"] == "20261231"
    assert parsed["time_scope"] == "range"
    assert parsed["metric"] == "total_pnl"


@pytest.mark.asyncio
async def test_parse_pnl_query_ai_uses_openai_for_rich_natural_language(monkeypatch):
    calls = []

    async def fake_chat(**kwargs):
        calls.append(kwargs)
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"year":2025,"period_start":"20250101","period_end":"20251231","time_scope":"year","intent":"top_customers","metric":"realized_pnl","ranking":"asc","limit":25,"customer_id":null,"security_code":"12345","confidence":0.93}'
                    }
                }
            ]
        }

    monkeypatch.setattr("cbas_linebot.features.analytics.pnl.openai_client.chat", fake_chat)
    monkeypatch.setattr("cbas_linebot.features.analytics.pnl.settings.openai_api_key", "sk-test")

    parsed = await parse_pnl_query_ai("去年已實現賠最多前25名，限定12345這檔")

    assert parsed["year"] == 2025
    assert parsed["metric"] == "realized_pnl"
    assert parsed["ranking"] == "asc"
    assert parsed["limit"] == 25
    assert parsed["security_code"] == "12345"
    assert parsed["parse_source"] == "openai"
    assert calls
    assert calls[0]["model"] == PNL_OPENAI_MODEL
    assert calls[0]["model"] == "gpt-5.5"
    assert calls[0]["temperature"] == 1
    assert calls[0]["response_format"]["type"] == "json_schema"


@pytest.mark.asyncio
async def test_parse_pnl_query_ai_falls_back_when_openai_unavailable(monkeypatch):
    async def broken_chat(**kwargs):
        raise RuntimeError("openai down")

    monkeypatch.setattr("cbas_linebot.features.analytics.pnl.openai_client.chat", broken_chat)
    monkeypatch.setattr("cbas_linebot.features.analytics.pnl.settings.openai_api_key", "sk-test")

    parsed = await parse_pnl_query_ai("2026賺最多的人前10名")

    assert parsed["year"] == 2026
    assert parsed["intent"] == "top_customers"
    assert parsed["ranking"] == "desc"
    assert parsed["parse_source"] == "deterministic_fallback"
    assert "parse_error" in parsed


def test_pnl_ai_endpoint_returns_safe_parse_skeleton(monkeypatch):
    monkeypatch.setattr(analytics_admin, "_fetch_pnl_summary", lambda parsed: [])
    app = FastAPI()
    app.include_router(analytics_router)
    client = TestClient(app)

    response = client.post("/api/analytics/pnl/ai", json={"text": "2026賺最多的人前10名"})

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["parsed"]["intent"] == "top_customers"
    assert data["parsed"]["year"] == 2026
    assert data["status"] in {"ok", "partial", "schema_ready_calculation_pending"}
    assert "ASSURR" in data["formula"]["realized_pnl"]
    assert "rows" in data


def test_pnl_ai_endpoint_renders_summary_table_rows(monkeypatch):
    sample = [
        {
            "CUSNAME": "王小明",
            "CUSID": "A123456789",
            "RealizedPnl": 1000,
            "UnrealizedPnl": -200,
            "PhysicalPnl": 300,
            "TotalPnl": 1100,
        }
    ]
    monkeypatch.setattr(analytics_admin, "_fetch_pnl_summary", lambda parsed: sample)
    app = FastAPI()
    app.include_router(analytics_router)
    client = TestClient(app)

    response = client.post("/api/analytics/pnl/ai", json={"text": "2026賺最多的人前10名"})

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["rows"] == sample
    assert data["columns"] == [
        "CUSNAME",
        "CUSID",
        "RealizedPnl",
        "UnrealizedPnl",
        "PhysicalPnl",
        "TotalPnl",
    ]


def test_pnl_summary_normalizes_as400_uppercase_aliases_to_nonzero_pnl():
    raw = [
        {
            "CUSNAME": "王小明",
            "CUSID": "A123456789",
            "REALIZEDPNL": 130627500,
            "UNREALIZEDPNL": 0,
            "PHYSICALPNL": 0,
            "TOTALPNL": 130627500,
        }
    ]

    rows = analytics_admin._normalize_pnl_summary_rows(raw)

    assert rows == [
        {
            "CUSNAME": "王小明",
            "CUSID": "A123456789",
            "RealizedPnl": 130627500,
            "UnrealizedPnl": 0,
            "PhysicalPnl": 0,
            "TotalPnl": 130627500,
        }
    ]


def test_merge_summary_keeps_names_from_unrealized_only_rows():
    rows = analytics_admin._merge_summary_components(
        realized_rows=[],
        unrealized_rows=[{"CUSNAME": "蘇冠宇", "CUSID": "E123677344"}],
        unrealized={"E123677344": -16899280},
        physical_rows=[],
        physical={},
        parsed={"metric": "total_pnl", "ranking": "asc", "limit": 10},
    )

    assert rows[0]["CUSNAME"] == "蘇冠宇"
    assert rows[0]["CUSID"] == "E123677344"
    assert rows[0]["UnrealizedPnl"] == -16899280


def test_pnl_detail_normalizes_as400_uppercase_aliases_for_frontend_table():
    rows = analytics_admin._normalize_pnl_detail_rows(
        [
            {
                "TYPE": "已實現",
                "TRADEDATE": "20221201",
                "SETTLEDATE": "20221205",
                "SEQNO": "ASCP22120008",
                "ORIGINALSEQNO": "ASOP22110007",
                "SECURITYCODE": "66701",
                "SECURITYNAME": "測試一",
                "QTY": 10,
                "CASHAMOUNT": 184400,
                "PNL": 71500,
            }
        ]
    )

    assert rows == [
        {
            "Type": "已實現",
            "TradeDate": "20221201",
            "SettleDate": "20221205",
            "SeqNo": "ASCP22120008",
            "OriginalSeqNo": "ASOP22110007",
            "SecurityCode": "66701",
            "SecurityName": "測試一",
            "Qty": 10,
            "CashAmount": 184400,
            "Pnl": 71500,
            "Warning": "",
            "CanMode": "",
            "CanType": "",
        }
    ]


def test_unrealized_detail_uses_asprod_trade_date_not_runtime_settlement_date():
    rows = analytics_admin._compute_unrealized_detail_rows(
        [
            {
                "CUSID": "A123456789",
                "CBCODE": "11011",
                "PRDID": "ASOP25010037",
                "TRDATE": "20250103",
                "OriginalSeqNo": "ASOP25010037",
                "SecurityName": "測試一",
                "CBTQTY": 1,
                "CBTCOST": 100,
                "PERRATE": 0,
            }
        ],
        [],
        {("11011", "20250103"): {"close": 100}, ("11011", "end"): {"close": 101}},
        year=2025,
    )

    assert rows[0]["Type"] == "未實現"
    assert rows[0]["TradeDate"] == "20250103"
    assert rows[0]["SettleDate"] == ""
    assert rows[0]["SecurityCode"] == "11011"
    assert rows[0]["Qty"] == 1
    assert rows[0]["Pnl"] == 1000


def test_pnl_detail_endpoint_returns_line_items(monkeypatch):
    sample = [
        {"Type": "已實現", "TradeDate": "20260105", "SecurityCode": "12345", "SecurityName": "測試一", "Pnl": 1000}
    ]
    monkeypatch.setattr(analytics_admin, "_fetch_pnl_detail", lambda cusid, year=None, security_code="", period_start=None, period_end=None, time_scope="year", metric="total_pnl": sample)
    app = FastAPI()
    app.include_router(analytics_router)
    client = TestClient(app)

    response = client.get("/api/analytics/pnl/detail", params={"cusid": "A123456789", "year": 2026, "security_code": "12345"})

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["rows"] == sample
