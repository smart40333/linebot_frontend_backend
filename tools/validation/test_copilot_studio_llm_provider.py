from __future__ import annotations

import inspect
import json

import pytest

from cbas_linebot.features.broadcast.admin import (
    BroadcastEmailSendReq,
    BroadcastSendReq,
    _coerce_ai_filter,
    _deterministic_ai_filter,
    _fetch_as400_holders,
    _fetch_as400_holders_all,
    _has_sell_detail_filter,
    _is_maturity_query,
    _is_top_inventory_query,
    _maturity_months,
    _to_as400_date,
    _top_inventory_limit,
)
from cbas_linebot.integrations.llm_providers.copilot_studio import extract_copilot_json_object


def test_extracts_power_automate_array_wrapped_json_string():
    payload = [
        json.dumps(
            {
                "security": "康舒二",
                "channel": None,
                "min_inventory_qty": None,
                "max_inventory_qty": None,
                "trade_date_before": "2026-04-14",
                "trade_date_after": None,
                "trade_date_from": None,
                "trade_date_to": None,
                "require_line_uid": False,
                "require_email": False,
                "name_contains": None,
                "cusid_contains": None,
                "needs_clarification": False,
                "clarification": None,
            },
            ensure_ascii=False,
        )
    ]

    parsed = extract_copilot_json_object(payload)

    assert parsed["security"] == "康舒二"
    assert parsed["trade_date_before"] == "2026-04-14"
    assert parsed["needs_clarification"] is False


def test_extracts_json_even_when_model_returns_markdown_fence():
    raw = """```json
    {
      "security": null,
      "channel": null,
      "min_inventory_qty": null,
      "max_inventory_qty": null,
      "trade_date_before": null,
      "trade_date_after": null,
      "trade_date_from": null,
      "trade_date_to": null,
      "require_line_uid": false,
      "require_email": false,
      "name_contains": null,
      "cusid_contains": null,
      "needs_clarification": true,
      "clarification": "請指定通知通路。"
    }
    ```"""

    parsed = extract_copilot_json_object(raw)

    assert parsed["security"] is None
    assert parsed["needs_clarification"] is True
    assert parsed["clarification"] == "請指定通知通路。"


def test_rejects_non_object_copilot_payload():
    with pytest.raises(ValueError):
        extract_copilot_json_object(["not json"])


def test_coerces_copilot_filter_schema_with_nulls_and_dates():
    parsed = _coerce_ai_filter(
        {
            "security": "康舒二",
            "channel": None,
            "min_inventory_qty": None,
            "max_inventory_qty": None,
            "trade_date_before": "2026-04-14",
            "trade_date_after": None,
            "trade_date_from": None,
            "trade_date_to": None,
            "require_line_uid": False,
            "require_email": False,
            "name_contains": None,
            "cusid_contains": None,
            "needs_clarification": False,
            "clarification": None,
        },
        "有交易日期在4/14前的康舒二的客戶名單",
    )

    assert parsed["security"] == "康舒二"
    assert parsed["channel"] is None
    assert parsed["trade_date_before"] == "2026-04-14"
    assert parsed["min_inventory_qty"] is None
    assert parsed["max_inventory_qty"] is None
    assert "summary" not in parsed


def test_coerces_sell_quantity_filters_and_detects_assurr_source():
    parsed = _coerce_ai_filter(
        {
            "security": "辛耘二",
            "channel": None,
            "trade_date_from": "2026-04-01",
            "trade_date_to": "2026-04-30",
            "sold_qty": 100,
            "min_sold_qty": None,
            "max_sold_qty": None,
            "needs_clarification": False,
        },
        "4月賣出100張辛耘二的用戶",
    )

    assert parsed["security"] == "辛耘二"
    assert parsed["trade_date_from"] == "2026-04-01"
    assert parsed["trade_date_to"] == "2026-04-30"
    assert parsed["sold_qty"] == 100
    assert parsed["min_sold_qty"] is None
    assert parsed["max_sold_qty"] is None
    assert _has_sell_detail_filter(parsed) is True


def test_normalizes_legacy_copilot_empty_values_and_removes_extra_fields():
    parsed = _coerce_ai_filter(
        {
            "security": "辛耘二",
            "channel": "any",
            "min_inventory_qty": 0,
            "max_inventory_qty": 0,
            "sold_qty": 0,
            "min_sold_qty": 20,
            "max_sold_qty": 0,
            "trade_date_before": "",
            "trade_date_after": "",
            "trade_date_from": "2026-04-01",
            "trade_date_to": "2026-04-30",
            "require_line_uid": False,
            "require_email": False,
            "name_contains": "",
            "cusid_contains": "",
            "summary": "今年4月有賣出辛耘二超過20張的用戶",
            "needs_clarification": False,
            "clarification": "",
        },
        "今年4月有賣出辛耘二超過20張的用戶",
    )

    assert parsed == {
        "security": "辛耘二",
        "channel": None,
        "min_inventory_qty": None,
        "max_inventory_qty": None,
        "sold_qty": None,
        "min_sold_qty": 20,
        "max_sold_qty": None,
        "trade_date_before": None,
        "trade_date_after": None,
        "trade_date_from": "2026-04-01",
        "trade_date_to": "2026-04-30",
        "require_line_uid": False,
        "require_email": False,
        "name_contains": None,
        "cusid_contains": None,
        "needs_clarification": False,
        "clarification": None,
    }


def test_converts_iso_date_to_assurr_duedate_format():
    assert _to_as400_date("2026-04-14") == "20260414"
    assert _to_as400_date("") == ""


def test_mixed_month_before_and_inventory_condition_does_not_clarify():
    parsed = _coerce_ai_filter(
        {
            "security": None,
            "channel": None,
            "min_inventory_qty": None,
            "max_inventory_qty": None,
            "trade_date_before": None,
            "needs_clarification": True,
            "clarification": "日期條件僅適用於賣出明細，請問您是指目前庫存或賣出記錄？",
        },
        "3月之前總庫存超過300張",
    )

    assert parsed["security"] is None
    assert parsed["min_inventory_qty"] == 300
    assert parsed["trade_date_before"] == "2026-03-31"
    assert parsed["needs_clarification"] is False
    assert parsed["clarification"] is None
    assert _has_sell_detail_filter(parsed) is True


def test_deterministically_recovers_sold_qty_when_copilot_asks_clarification():
    parsed = _coerce_ai_filter(
        {
            "security": "辛耘二",
            "trade_date_from": "2026-04-01",
            "trade_date_to": "2026-04-30",
            "needs_clarification": True,
            "clarification": "賣出100張屬於交易數量條件，目前欄位僅支援庫存數量。",
        },
        "今年4月賣出100張辛耘二的用戶",
    )

    assert parsed["sold_qty"] == 100
    assert parsed["needs_clarification"] is False
    assert parsed["clarification"] is None


def test_detects_top_inventory_query_and_limit():
    assert _is_top_inventory_query("截至今天為止 庫存最高的客戶") is True
    assert _is_top_inventory_query("庫存前10名客戶") is True
    assert _is_top_inventory_query("庫存排名前十的客戶") is True
    assert _top_inventory_limit("庫存前10名客戶") == 10
    assert _top_inventory_limit("庫存排名前十的客戶") == 10
    assert _top_inventory_limit("庫存前二十名客戶") == 20
    assert _top_inventory_limit("截至今天為止 庫存最高的客戶") == 1
    assert _is_top_inventory_query("3月之前賣出最多的客戶") is False


def test_asprod_inventory_queries_are_limited_to_aso_txtype():
    for fn in (_fetch_as400_holders, _fetch_as400_holders_all):
        source = inspect.getsource(fn)
        assert "FSPFLIB.ASPROD" in source
        assert "a.TXTYPE = 'ASO'" in source


def test_detects_maturity_query_and_month_window():
    assert _is_maturity_query("擁有三個月內就到期的標的的客戶") is True
    assert _maturity_months("擁有三個月內就到期的標的的客戶") == 3
    assert _maturity_months("六個月內到期的標的客戶") == 6
    assert _is_maturity_query("庫存排名前十的客戶") is False


def test_send_payloads_accept_ai_filter_without_security():
    line_req = BroadcastSendReq(message="通知內容", ai_filter_text="庫存排名前十的客戶", recipients=["A123"])
    email_req = BroadcastEmailSendReq(subject="主旨", body="內文", ai_filter_text="有 Email 且庫存 5 張以上的客戶")

    assert line_req.security == ""
    assert line_req.ai_filter_text == "庫存排名前十的客戶"
    assert email_req.security == ""
    assert email_req.ai_filter_text == "有 Email 且庫存 5 張以上的客戶"


def test_deterministic_fallback_parses_inventory_range_without_security():
    parsed = _deterministic_ai_filter("庫存介於200~500張之間的客戶")

    assert parsed["security"] is None
    assert parsed["min_inventory_qty"] == 200
    assert parsed["max_inventory_qty"] == 500
    assert parsed["needs_clarification"] is False
