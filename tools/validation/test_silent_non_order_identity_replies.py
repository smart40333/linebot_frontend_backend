"""Business rule: only confirmed order-trading and identity-verification flows may reply to LINE customers.

Quota, settlement, FAQ/system-help, unclear, and generic crash fallback must stay silent on LINE.
They may still write audit/admin records so staff can handle them internally.

Exception: a human/admin clicking quota confirmation in the back-office is an
operator-approved outbound message, not an LLM automatic reply, so it must push.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_quota_admin_confirm_pushes_customer_and_logs(monkeypatch):
    from cbas_linebot.features.quota import admin as quota_admin
    from cbas_linebot.features.quota import repo as quota_repo
    from cbas_linebot.features.identity import repo as identity_repo
    from cbas_linebot.integrations import line_client
    from cbas_linebot.storage.repos import message_log

    pushes: list[tuple[str, str]] = []
    assistant_logs: list[dict] = []
    marked: list[tuple[int, int, str]] = []
    broadcasts: list[dict] = []

    async def fake_get_by_cusid(cusid):
        return {"LineID": "U_ADMIN", "CUSNAME": "測試客戶"}

    async def fake_push(line_id, text):
        pushes.append((line_id, text))

    async def fake_msg_insert(**kwargs):
        assistant_logs.append(kwargs)
        return 1

    async def fake_mark_quota_replied(quota_asking_id, qty, msg):
        marked.append((quota_asking_id, qty, msg))

    async def fake_broadcast(payload):
        broadcasts.append(payload)

    monkeypatch.setattr(identity_repo, "get_by_cusid", fake_get_by_cusid)
    monkeypatch.setattr(line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(quota_repo, "mark_quota_replied", fake_mark_quota_replied)
    monkeypatch.setattr(quota_admin.broadcaster, "broadcast", fake_broadcast)

    res = await quota_admin.quota_respond(
        quota_admin.QuotaRespondReq(
            quota_asking_id=55,
            cusid="a123456789",
            security_code="12345",
            security_name="測試債一",
            provided_qty=10,
        )
    )

    expected = "此檔測試債一（12345）可以給您10張額度。"
    assert pushes == [("U_ADMIN", expected)]
    assert assistant_logs and assistant_logs[0]["content"] == expected
    assert assistant_logs[0]["tool_result"] == {"pushed": True}
    assert marked == [(55, 10, expected)]
    assert any(ev.get("ev") == "QUOTA-REPLY" for ev in broadcasts)
    assert res["pushed"] is True


@pytest.mark.asyncio
async def test_incomplete_order_prompt_still_pushes_customer(monkeypatch):
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.integrations import line_client
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    pushes: list[tuple[str, str]] = []
    assistant_logs: list[str] = []
    task_updates: list[dict] = []

    async def fake_find_by_code(code):
        return {"code": code, "name": "測試債一"}

    async def fake_push(line_id, text):
        pushes.append((line_id, text))

    async def fake_msg_insert(**kwargs):
        if kwargs.get("role") == "assistant":
            assistant_logs.append(kwargs.get("content", ""))
        return 1

    async def fake_update(task_id, **kwargs):
        task_updates.append(kwargs)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find_by_code)
    monkeypatch.setattr(line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)

    await order_handler.handle(
        intent=IntentResult(
            intent=Intent.ORDER,
            security_code="12345",
            bs="B",
            quantity=10,
            price=0,
        ),
        line_id="U_ORDER",
        text="買 12345 10張",
        cusid="A123456789",
        cusname="測試客戶",
        task_id=99,
    )

    assert len(pushes) == 1
    assert pushes[0][0] == "U_ORDER"
    assert "委託價格" in pushes[0][1]
    assert assistant_logs == [pushes[0][1]]
    assert any(update.get("status") == "waiting_user" for update in task_updates)


@pytest.mark.asyncio
async def test_quota_handler_registers_inquiry_without_line_reply(monkeypatch):
    from cbas_linebot.features.quota import handler as quota_handler
    from cbas_linebot.features.quota import repo as quota_repo
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    pushes: list[str] = []
    assistant_logs: list[str] = []
    task_updates: list[dict] = []

    async def fake_find_by_code(code):
        return {"code": code, "name": "測試債一"}

    async def fake_insert_quota_asking(**kwargs):
        return 7

    async def fake_insert_log(**kwargs):
        return 8

    async def fake_push(line_id, text):
        pushes.append(text)

    async def fake_msg_insert(**kwargs):
        if kwargs.get("role") == "assistant":
            assistant_logs.append(kwargs.get("content", ""))
        return 1

    async def fake_update(task_id, **kwargs):
        task_updates.append(kwargs)

    async def fake_close(*args, **kwargs):
        pass

    monkeypatch.setattr(order_repo, "find_by_code", fake_find_by_code)
    monkeypatch.setattr(quota_repo, "insert_quota_asking", fake_insert_quota_asking)
    monkeypatch.setattr(quota_repo, "insert_log", fake_insert_log)
    monkeypatch.setattr(quota_handler.admin_client, "notify_quota", lambda *a, **k: None)
    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await quota_handler.handle(
        intent=IntentResult(intent=Intent.QUOTA, security_code="12345", quantity=10),
        line_id="U1",
        text="12345 還有額度嗎",
        cusid="A123456789",
        cusname="測試客戶",
        task_id=101,
    )

    assert pushes == []
    assert assistant_logs == ["已為您登記查詢「測試債一」 10 張的額度，後台會再為您確認，謝謝。"]
    assert any("quota inquiry" in u.get("summary", "") for u in task_updates)


@pytest.mark.asyncio
async def test_settlement_handler_relays_to_teams_without_line_reply(monkeypatch):
    from cbas_linebot.features.settlement import handler as settlement_handler
    from cbas_linebot.features.settlement import repo as settlement_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    pushes: list[str] = []
    assistant_logs: list[str] = []

    async def fake_insert(**kwargs):
        return 77

    async def fake_mark_sent(*args, **kwargs):
        pass

    async def fake_relay(payload):
        return True, "ok"

    async def fake_push(line_id, text):
        pushes.append(text)

    async def fake_msg_insert(**kwargs):
        if kwargs.get("role") == "assistant":
            assistant_logs.append(kwargs.get("content", ""))
        return 1

    async def fake_update(*args, **kwargs):
        pass

    async def fake_close(*args, **kwargs):
        pass

    monkeypatch.setattr(settlement_repo, "insert", fake_insert)
    monkeypatch.setattr(settlement_repo, "mark_sent", fake_mark_sent)
    monkeypatch.setattr(settlement_handler.teams_client, "relay", fake_relay)
    monkeypatch.setattr(settlement_handler.admin_client, "notify_feed", lambda *a, **k: None)
    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await settlement_handler.handle(
        intent=IntentResult(intent=Intent.SETTLEMENT, summary="詢問交割款"),
        line_id="U1",
        text="明天要繳多少交割款",
        cusid="A123456789",
        cusname="測試客戶",
        task_id=102,
    )

    assert pushes == []
    assert assistant_logs == [settlement_handler.REPLY_RELAYED]


@pytest.mark.asyncio
async def test_faq_handler_logs_low_confidence_without_line_reply(monkeypatch):
    from cbas_linebot.features.faq import handler as faq_handler
    from cbas_linebot.features.faq import repo as faq_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

    pushes: list[str] = []
    handoffs: list[str] = []
    assistant_logs: list[str] = []
    system_logs: list[str] = []

    async def fake_search_faq(*args, **kwargs):
        return {"results": []}

    async def fake_keyword_search(*args, **kwargs):
        return []

    async def fake_handoff_insert(**kwargs):
        handoffs.append(kwargs.get("reason", ""))
        return 1

    async def fake_push(line_id, text):
        pushes.append(text)

    async def fake_msg_insert(**kwargs):
        if kwargs.get("role") == "assistant":
            assistant_logs.append(kwargs.get("content", ""))
        if kwargs.get("role") == "system":
            system_logs.append(kwargs.get("content", ""))
        return 1

    async def fake_update(*args, **kwargs):
        pass

    async def fake_close(*args, **kwargs):
        pass

    monkeypatch.setattr(faq_handler, "search_faq", fake_search_faq)
    monkeypatch.setattr(faq_repo, "faq_keyword_search", fake_keyword_search)
    monkeypatch.setattr(handoff_log, "insert", fake_handoff_insert)
    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await faq_handler.handle(
        intent=IntentResult(intent=Intent.CBAS_QA, summary="FAQ"),
        line_id="U1",
        text="CBAS 是什麼",
        cusid="A123456789",
        cusname="測試客戶",
        task_id=103,
    )

    assert pushes == []
    assert assistant_logs == []
    assert system_logs == [f"internal FAQ draft (not pushed to LINE): {faq_handler.HANDOFF_TEXT}"]
    assert handoffs == ["FAQ low confidence top_score=None"]


@pytest.mark.asyncio
async def test_unclear_handler_and_fallback_do_not_line_reply(monkeypatch):
    from cbas_linebot.features.unclear import handler as unclear_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

    pushes: list[str] = []
    assistant_logs: list[str] = []
    handoffs: list[str] = []

    async def fake_push(line_id, text):
        pushes.append(text)

    async def fake_msg_insert(**kwargs):
        if kwargs.get("role") == "assistant":
            assistant_logs.append(kwargs.get("content", ""))
        return 1

    async def fake_update(*args, **kwargs):
        pass

    async def fake_close(*args, **kwargs):
        pass

    async def fake_handoff_insert(**kwargs):
        handoffs.append(kwargs.get("reason", ""))
        return 1

    monkeypatch.setattr(message_log, "insert", fake_msg_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)
    monkeypatch.setattr(handoff_log, "insert", fake_handoff_insert)

    await unclear_handler.handle(
        intent=IntentResult(intent=Intent.UNCLEAR, confidence="low"),
        line_id="U1",
        text="hi",
        cusid="A123456789",
        cusname="測試客戶",
        task_id=104,
    )
    await unclear_handler.fallback(line_id="U1", task_id=105, reason="handler crash")

    assert pushes == []
    assert assistant_logs == [unclear_handler.GREETING_REPLY, unclear_handler.FAILSAFE]
    assert handoffs == ["handler crash"]
