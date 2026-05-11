"""Regression tests for smart bare-name order dialogue fixes.

Customers often type short order drafts such as "宇瞻10張". The backend must
normalize classifier output deterministically, default missing buy/sell to buy
when no explicit sell token exists, resolve a single CB candidate for customer
clarity, and ask only for the missing price before final order confirmation.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_bare_chinese_name_qty_defaults_buy_and_asks_price_only(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    csv_dir = tmp_path / "csv" / "uat"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    pushed: list[str] = []
    saved_states: list[dict] = []
    fuzzy_queries: list[str] = []

    async def fake_find(q):
        return None

    async def fake_fuzzy(q, limit=5):
        fuzzy_queries.append(q)
        return [{"code": "82711", "name": "宇瞻一"}]

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_update(task_id, *, state=None, **kwargs):
        if state is not None:
            saved_states.append(state)

    async def fake_msglog(**kw):
        return 1

    async def fake_close(*a, **kw):
        pass

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    # Simulates the real bad classifier output seen in logs: Chinese name in
    # security_code, no buy/sell. Backend must fix this without relying on LLM.
    intent = IntentResult(
        intent=Intent.ORDER,
        confidence="high",
        security_code="宇瞻",
        security_name="",
        bs="",
        quantity=10,
        price=0.0,
    )

    await order_handler.handle(
        intent=intent,
        line_id="U_X",
        text="宇瞻10張",
        cusid="A123456789",
        cusname="測試一",
        task_id=99,
        line_message_id="m_bare_name_qty",
    )

    assert list(csv_dir.glob("*.csv")) == []
    assert fuzzy_queries == ["宇瞻"]
    assert pushed == [
        "已為您找到 1 檔對應的可轉債：宇瞻一 (82711)。\n"
        "請問「宇瞻一 (82711)」10 張的委託價格是多少？例如：176"
    ]
    order_state = saved_states[-1]["order"]
    assert order_state["security_code"] == "82711"
    assert order_state["security_name"] == "宇瞻一"
    assert order_state["bs"] == "B"
    assert order_state["quantity"] == 10
    assert order_state["missing_fields"] == ["價格"]
    assert order_state["pending_slot_fill"] is True


def test_order_normalizer_promotes_nonnumeric_code_to_name_and_defaults_buy():
    from cbas_linebot.features.order.handler import normalize_order_intent
    from cbas_linebot.intents import Intent, IntentResult

    intent = IntentResult(
        intent=Intent.ORDER,
        confidence="high",
        security_code="宇瞻",
        security_name="",
        bs="",
        quantity=10,
        price=0,
    )

    normalized = normalize_order_intent(intent, text="宇瞻 10張")

    assert normalized.security_code == ""
    assert normalized.security_name == "宇瞻"
    assert normalized.bs == "B"
    assert normalized.quantity == 10


@pytest.mark.asyncio
async def test_classifier_normalizer_recognizes_bare_name_qty_as_order(monkeypatch):
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.agent import orchestrator

    events: list[tuple] = []

    async def fake_claim(**kwargs):
        return None, False

    async def fake_resolve(line_id):
        return {"line_id": line_id, "bound": True, "cusid": "A123456789", "cusname": "測試一"}

    async def fake_get_or_create_active_task(line_id, cusid):
        return 123

    async def fake_insert(**kwargs):
        return 1

    async def fake_task_update(*args, **kwargs):
        pass

    async def fake_get_active_state(line_id):
        return 123, {}

    async def fake_active_summary(line_id):
        return None

    async def fake_classify_message(**kwargs):
        return IntentResult(intent=Intent.UNCLEAR, confidence="low", summary="llm missed bare order")

    async def fake_dispatch(**kwargs):
        intent = kwargs["intent"]
        events.append((intent.intent, intent.security_name, intent.quantity, intent.bs, intent.price))

    monkeypatch.setattr(orchestrator, "_resolve_customer", fake_resolve)
    monkeypatch.setattr(orchestrator, "_get_or_create_active_task", fake_get_or_create_active_task)
    monkeypatch.setattr(orchestrator, "_active_task_summary", fake_active_summary)
    monkeypatch.setattr(orchestrator.message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(orchestrator.message_log, "insert", fake_insert)
    monkeypatch.setattr(orchestrator.task_repo, "update", fake_task_update)
    monkeypatch.setattr(orchestrator.task_repo, "get_active_state", fake_get_active_state)
    monkeypatch.setattr(orchestrator, "classify_message", fake_classify_message)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)

    await orchestrator.handle_user_message(line_id="U_X", text="宇瞻10張", line_message_id=None)

    assert events == [(Intent.ORDER, "宇瞻", 10, "B", 0.0)]
