"""Regression tests for UAT round-3 followups.

These cover the highest-priority real LINE UX issue from the UAT findings:
a stale order pending_confirmation must not swallow unrelated customer messages
like greetings / quota questions forever. They also lock the classifier prompt
rule that Chinese CB names belong in security_name, not security_code.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_pending_confirmation_greeting_escapes_to_classifier(monkeypatch):
    """A stale order confirmation must not answer 'hi' with order '沒讀懂'.

    The orchestrator should cancel/close the stale confirmation task and then
    classify+dispatch the current message normally, so unclear.handle can send
    the friendly greeting reply.
    """
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    events: list[tuple] = []

    async def fake_claim(**kwargs):
        events.append(("claim", kwargs["line_message_id"]))
        return 1001, False

    async def fake_attach(msg_id, **kwargs):
        events.append(("attach", msg_id, kwargs.get("task_id")))

    async def fake_insert(**kwargs):
        events.append(("msg_insert", kwargs.get("role"), kwargs.get("task_id"), kwargs.get("content")))
        return 2001

    async def fake_get_by_line_id(line_id):
        return {"CUSID": "A123456789", "CUSNAME": "測試一", "Email": "test1@abc.com"}

    async def fake_get_active(line_id):
        return {"TaskID": 38, "TaskType": "order", "Status": "waiting_user", "Summary": "awaiting CB confirmation"}

    async def fake_get_active_state(line_id):
        return 38, {"order": {"pending_confirmation": True, "fuzzy_candidates": [{"code": "82993", "name": "群聯三"}]}}

    async def fake_update(task_id, **kwargs):
        events.append(("update", task_id, kwargs))

    async def fake_close(task_id, status="done"):
        events.append(("close", task_id, status))

    async def fake_create(**kwargs):
        events.append(("create", kwargs))
        return 39

    async def fake_classify_message(**kwargs):
        events.append(("classify", kwargs["text"], kwargs.get("active_task")))
        return IntentResult(intent=Intent.UNCLEAR, confidence="low", summary="greeting")

    async def fake_dispatch(**kwargs):
        events.append(("dispatch", kwargs["intent"].intent, kwargs["task_id"], kwargs["text"]))

    async def must_not_continue_confirmation(**kwargs):  # pragma: no cover - failure path
        raise AssertionError("stale pending_confirmation swallowed a greeting")

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(orchestrator.identity_repo, "get_by_line_id", fake_get_by_line_id)
    monkeypatch.setattr(task_repo, "get_active", fake_get_active)
    monkeypatch.setattr(task_repo, "get_active_state", fake_get_active_state)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)
    monkeypatch.setattr(task_repo, "create", fake_create)
    monkeypatch.setattr(orchestrator, "classify_message", fake_classify_message)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)
    monkeypatch.setattr(order_handler, "continue_confirmation", must_not_continue_confirmation)

    await orchestrator.handle_user_message(line_id="U_X", text="hi", line_message_id="m_escape_hi")

    assert ("close", 38, "cancelled") in events
    assert any(e[0] == "create" for e in events), events
    assert any(e[0] == "classify" and e[1] == "hi" for e in events), events
    assert any(e[0] == "dispatch" and e[1] == Intent.UNCLEAR and e[2] == 39 for e in events), events


@pytest.mark.asyncio
async def test_pending_confirmation_order_correction_stays_in_confirmation(monkeypatch):
    """Order-shaped corrections like '5張' must still go to continue_confirmation."""
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.storage.repos import message_log, task as task_repo

    events: list[tuple] = []

    async def fake_claim(**kwargs): return 1002, False
    async def fake_attach(*args, **kwargs): pass
    async def fake_get_by_line_id(line_id): return {"CUSID": "A123456789", "CUSNAME": "測試一"}
    async def fake_get_active(line_id): return {"TaskID": 38, "TaskType": "order", "Status": "waiting_user", "Summary": "awaiting CB confirmation"}
    async def fake_get_active_state(line_id): return 38, {"order": {"pending_confirmation": True, "bs": "S", "quantity": 1, "price": 189, "fuzzy_candidates": [{"code": "82993", "name": "群聯三"}]}}
    async def fake_update(*args, **kwargs): pass

    async def fake_continue_confirmation(**kwargs):
        events.append(("continue_confirmation", kwargs["text"], kwargs["task_id"]))

    async def must_not_classify(**kwargs):  # pragma: no cover - failure path
        raise AssertionError("order correction should stay in confirmation")

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(orchestrator.identity_repo, "get_by_line_id", fake_get_by_line_id)
    monkeypatch.setattr(task_repo, "get_active", fake_get_active)
    monkeypatch.setattr(task_repo, "get_active_state", fake_get_active_state)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(order_handler, "continue_confirmation", fake_continue_confirmation)
    monkeypatch.setattr(orchestrator, "classify_message", must_not_classify)

    await orchestrator.handle_user_message(line_id="U_X", text="5張", line_message_id="m_qty_fix")

    assert events == [("continue_confirmation", "5張", 38)]


def test_classifier_prompt_distinguishes_numeric_code_from_chinese_name():
    from cbas_linebot.intents import classifier

    system = classifier.SYSTEM
    assert "security_code" in system
    assert "security_name" in system
    assert "數字" in system or "numeric" in system.lower()
    assert "中文" in system
    assert "宇瞻" in system and "群聯三" in system
