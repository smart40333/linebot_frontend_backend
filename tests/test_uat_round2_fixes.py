"""Regression tests for the four UAT-round-2 fixes (2026-05-06).

  Bug 4 — "hi" / "午安" / "有人嗎" / "聯絡我們" routed to unclear handler
          and got the long CLARIFY dump. Now: greeting-shaped messages
          get the short friendly opener.

  Bug 5 — Submitting a corrected identity (測試二 → 測試一) left the
          first attempt orphaned in Pending_Identify. Now: every
          identity submission first deletes any Pending row for the
          same LineID; the already-bound short-circuit also clears
          Pending so the dashboard 待驗證 count stops accumulating.

  Bug 6 — Order handler cleared the customer's CB hint when the exact
          lookup failed and qty/price weren't both filled. The slot-
          fill state then reported 證券代號 missing on the next turn,
          forcing the customer to re-type the CB. Now: handler keeps
          the raw intent.security_code / security_name on lookup miss
          so continue_slot_fill can re-resolve via fuzzy when the
          missing slots arrive.

  Bug 7 — Fuzzy-confirmation prompts opened with 「找不到完全相符的可
          轉債代號」, which read like an error even though the next
          line was actually proposing a match. Reworded to
          「已為您找到 1 檔對應的可轉債」 (single) / 「已為您找到 N 檔
          可能對應的可轉債」 (multi).
"""

from __future__ import annotations

import pytest


# ─── Bug 4 — greeting detection ──────────────────────────────────────────

from cbas_linebot.features.unclear.handler import looks_like_greeting


@pytest.mark.parametrize("msg", [
    "hi", "Hi", "HI", "hello",
    "您好", "你好", "嗨",
    "午安", "早安", "晚安",
    "有人嗎", "有人在嗎", "在嗎?",
    "聯絡我們", "請問", "客服",
    "謝謝", "感謝",
    "test", "測試",
])
def test_bug4_greeting_examples(msg):
    assert looks_like_greeting(msg) is True, f"{msg!r} should be greeting-shaped"


@pytest.mark.parametrize("msg", [
    "我要買進36913 8張 122.65",
    "我的額度還剩多少",
    "明天要繳多少交割款",
    "什麼是 CBAS",
    "登入卡住怎麼辦",
    "",
    "          ",
    "我想下單買宇瞻可轉債 10張 145元 急著要 謝謝您",  # long → not a greeting
])
def test_bug4_non_greeting_examples(msg):
    assert looks_like_greeting(msg) is False, f"{msg!r} should NOT be greeting"


@pytest.mark.asyncio
async def test_bug4_unclear_handler_records_greeting_without_line_reply(monkeypatch):
    """Current production rule: unclear/greeting messages stay silent on LINE.

    Greeting detection is still kept for dashboard/task summaries, but the bot
    only replies to confirmed order-trading and identity-verification flows.
    """
    from cbas_linebot.features.unclear import handler as unclear_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    pushes: list[str] = []
    assistant_logs: list[str] = []
    summaries: list[str] = []

    async def fake_push(line_id, text): pushes.append(text)
    async def fake_msglog(**kw):
        if kw.get("role") == "assistant": assistant_logs.append(kw.get("content", ""))
        return 1
    async def fake_update(task_id, **kw):
        if "summary" in kw: summaries.append(kw["summary"])
    async def fake_close(*a, **kw): pass

    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await unclear_handler.handle(
        intent=IntentResult(intent=Intent.UNCLEAR, confidence="low"),
        line_id="U_X", text="hi", cusid="E1", cusname=None, task_id=1,
    )
    assert pushes == []
    assert assistant_logs == [unclear_handler.GREETING_REPLY]
    assert any(s.startswith("greeting:") for s in summaries)


@pytest.mark.asyncio
async def test_bug4_unclear_handler_records_real_question_without_line_reply(monkeypatch):
    """Non-greeting unclear messages also stay silent under current rule."""
    from cbas_linebot.features.unclear import handler as unclear_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    pushes: list[str] = []
    assistant_logs: list[str] = []
    summaries: list[str] = []
    async def fake_push(line_id, text): pushes.append(text)
    async def fake_msglog(**kw):
        if kw.get("role") == "assistant": assistant_logs.append(kw.get("content", ""))
        return 1
    async def fake_update(*a, **kw):
        if "summary" in kw: summaries.append(kw["summary"])
    async def fake_close(*a, **kw): pass

    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await unclear_handler.handle(
        intent=IntentResult(intent=Intent.UNCLEAR, confidence="low"),
        line_id="U_X", text="我有一個問題不知道怎麼問",
        cusid="E1", cusname=None, task_id=1,
    )
    assert pushes == []
    assert assistant_logs == [unclear_handler.CLARIFY]
    assert any(s.startswith("unclear:") for s in summaries)


# ─── Bug 5 — identity correction: clean up stale Pending ─────────────────

@pytest.mark.asyncio
async def test_bug5_already_bound_clears_pending(monkeypatch):
    """When already-bound short-circuit fires, any stale Pending rows
    for THIS LineID must be deleted (the prior typo'd submissions)."""
    from cbas_linebot.features.identity import intake, notifications, repo
    from cbas_linebot.integrations import admin_client
    from cbas_linebot.storage.repos import task as task_repo

    LID = "U_FIX5"
    deletes: list[str] = []

    async def fake_get_by_line_id(line_id):
        # UAT round-4: already-bound short-circuit is gated on the
        # LineID lookup, not on the (Name, Email) match. Mock the
        # LineID lookup to return a row with a CUSID so the new code
        # path fires.
        return {"CUSID": "A1", "CUSNAME": "測試一",
                "LineID": line_id, "Email": "test1@abc.com"}

    async def fake_pending_get(line_id): return None

    async def fake_find(n, e):
        return [{"CUSID": "A1", "CUSNAME": "測試一",
                 "LineID": LID, "Email": "test1@abc.com"}]

    async def fake_pending_delete(line_id):
        deletes.append(line_id)
        return 2  # pretend 2 stale rows were waiting

    async def fake_already(**kw): return True
    def _noop(*a, **k): pass
    async def _au(*a, **k): pass

    monkeypatch.setattr(repo, "get_by_line_id", fake_get_by_line_id)
    monkeypatch.setattr(repo, "pending_get", fake_pending_get)
    monkeypatch.setattr(repo, "find_by_name_email", fake_find)
    monkeypatch.setattr(repo, "pending_delete", fake_pending_delete)
    monkeypatch.setattr(notifications, "push_already_bound", fake_already)
    monkeypatch.setattr(admin_client, "notify_feed", _noop)
    monkeypatch.setattr(admin_client, "fire", _noop)
    monkeypatch.setattr(intake.admin_client, "notify_feed", _noop)
    monkeypatch.setattr(intake.admin_client, "fire", _noop)
    monkeypatch.setattr(task_repo, "update", _au)
    monkeypatch.setattr(task_repo, "close", _au)

    result = await intake._verify_and_bind_or_queue(
        line_id=LID, name="測試一", email="test1@abc.com",
        original_text="測試一 test1@abc.com", task_id=200,
    )
    assert result["already_bound"] is True
    assert result["cleared_pending"] == 2
    assert deletes == [LID]


@pytest.mark.asyncio
async def test_bug5_new_pending_replaces_old(monkeypatch):
    """When the customer's new submission still doesn't match (typo),
    the old Pending row for this LineID is deleted before the new one
    is inserted — Pending stays at most 1 per LineID."""
    from cbas_linebot.features.identity import intake, notifications, repo
    from cbas_linebot.integrations import admin_client
    from cbas_linebot.storage.repos import task as task_repo

    LID = "U_FIX5b"

    async def fake_find(n, e): return []  # no candidates → queue path
    deletes: list[str] = []
    inserts: list[tuple] = []

    async def fake_pending_delete(line_id):
        deletes.append(line_id)
        return 1  # one prior typo row removed

    async def fake_pending_insert(line_id, name, email, txt):
        inserts.append((line_id, name, email))
        return 9

    async def fake_pending_msg(**k): return True
    def _noop(*a, **k): pass
    async def _au(*a, **k): pass

    monkeypatch.setattr(repo, "find_by_name_email", fake_find)
    monkeypatch.setattr(repo, "pending_delete", fake_pending_delete)
    monkeypatch.setattr(repo, "pending_insert", fake_pending_insert)
    monkeypatch.setattr(notifications, "push_bind_pending", fake_pending_msg)
    monkeypatch.setattr(admin_client, "notify_pending", _noop)
    monkeypatch.setattr(admin_client, "notify_feed", _noop)
    monkeypatch.setattr(admin_client, "fire", _noop)
    monkeypatch.setattr(intake.admin_client, "notify_pending", _noop)
    monkeypatch.setattr(intake.admin_client, "notify_feed", _noop)
    monkeypatch.setattr(intake.admin_client, "fire", _noop)
    monkeypatch.setattr(task_repo, "update", _au)
    monkeypatch.setattr(task_repo, "close", _au)

    result = await intake._verify_and_bind_or_queue(
        line_id=LID, name="測試三", email="test3@abc.com",
        original_text="測試三 test3@abc.com", task_id=201,
    )
    assert result.get("queued") is True
    assert result.get("replaced_pending") == 1
    assert deletes == [LID]
    assert inserts == [(LID, "測試三", "test3@abc.com")]


# ─── Bug 6 — handler preserves raw CB hint on lookup miss ────────────────

@pytest.mark.asyncio
async def test_bug6_partial_order_preserves_cb_hint(monkeypatch, tmp_path):
    """User says '宇瞻買進10張' (no price). Bot must save state with
    security_name='宇瞻' and security_code='' so the next turn can resolve
    it via fuzzy — and must NOT include 證券代號 in missing fields."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    csv_dir = tmp_path / "csv" / "uat"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    pushed_texts: list[str] = []
    saved_states: list[dict] = []

    async def fake_find(q): return None  # exact lookup fails
    async def fake_fuzzy(q, limit=5): return []
    async def fake_push(line_id, text): pushed_texts.append(text)

    async def fake_update(task_id, *, status=None, state=None, **kw):
        if state is not None:
            saved_states.append(state)

    async def fake_msglog(**kw): return 1
    async def fake_close(*a, **kw): pass

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    intent = IntentResult(
        intent=Intent.ORDER, confidence="high",
        security_code="宇瞻", security_name="",
        bs="B", quantity=10, price=0.0,
    )
    await order_handler.handle(
        intent=intent, line_id="U_X", text="宇瞻買進10張",
        cusid="E1", cusname=None, task_id=99,
        line_message_id="m_partial",
    )

    # No CSV — slot fill mode.
    assert list(csv_dir.glob("*.csv")) == []

    # The slot-fill prompt must NOT mention 證券代號.
    assert pushed_texts and "證券代號" not in pushed_texts[0], (
        f"prompt should ask only for the missing slot, got: {pushed_texts[0]!r}"
    )
    # The saved state must normalize the raw hint into security_name and only flag price as missing.
    order_state = saved_states[-1].get("order") or {}
    assert order_state.get("security_code") == "", (
        f"security_code must be numeric only, got {order_state}"
    )
    assert order_state.get("security_name") == "宇瞻", (
        f"raw CB hint must survive as security_name, got {order_state}"
    )
    assert order_state.get("missing_fields") == ["價格"]
    assert order_state.get("pending_slot_fill") is True


@pytest.mark.asyncio
async def test_bug6_continuation_resolves_via_fuzzy(monkeypatch, tmp_path):
    """After bug 6, when the user replies '145' and continue_slot_fill
    re-enters handle(), the raw hint '宇瞻' triggers fuzzy search
    (now bs+qty+price are all set) → 1 candidate → confirm prompt."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import message_log, task as task_repo

    csv_dir = tmp_path / "csv" / "uat"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    pushed: list[str] = []
    saved_pendings: list[dict] = []

    async def fake_find(q): return None
    async def fake_fuzzy(q, limit=5):
        return [{"code": "82711", "name": "宇瞻一"}] if "宇瞻" in q else []
    async def fake_push(line_id, text): pushed.append(text)
    async def fake_msglog(**kw): return 1
    async def fake_update(task_id, **kw): pass
    async def fake_close(*a, **kw): pass

    # Capture pending_confirmation save by patching the helper.
    orig_save = order_handler._save_pending_confirmation

    async def fake_save_pending(**kw):
        saved_pendings.append(kw)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)
    monkeypatch.setattr(order_handler, "_save_pending_confirmation",
                        fake_save_pending)

    state = {
        "order": {
            "security_code": "宇瞻", "security_name": "",
            "bs": "B", "quantity": 10, "price": 0,
            "missing_fields": ["價格"], "pending_slot_fill": True,
        }
    }
    await order_handler.continue_slot_fill(
        text="145", line_id="U_X", cusid="E1", cusname=None,
        task_id=99, state=state, line_message_id="m_resume",
    )

    # No CSV (fuzzy ask first).
    assert list(csv_dir.glob("*.csv")) == []
    # Bot must ask confirmation with the resolved CB.
    assert pushed and ("宇瞻一" in pushed[0] or "82711" in pushed[0])
    # And save pending_confirmation state with the right values.
    assert saved_pendings and saved_pendings[0]["candidates"][0]["code"] == "82711"
    assert saved_pendings[0]["price"] == 145.0


# ─── Bug 7 — fuzzy confirm prompt rewording ─────────────────────────────

def test_bug7_confirm_single_no_longer_says_not_found():
    from cbas_linebot.features.order.handler import _ask_confirm_single
    msg = _ask_confirm_single("群聯三", "82993", "S", 7, 178.0)
    assert "找不到" not in msg, (
        f"single-confirm prompt must not open with 找不到, got: {msg!r}"
    )
    assert "已為您找到" in msg or "找到" in msg
    assert "群聯三" in msg and "82993" in msg
    assert "賣出" in msg and "7" in msg


def test_bug7_choose_no_longer_says_not_found():
    from cbas_linebot.features.order.handler import _ask_choose
    msg = _ask_choose(
        [{"code": "82993", "name": "群聯三"},
         {"code": "82994", "name": "群聯四"}],
        "S", 7, 178.0,
    )
    assert "找不到" not in msg
    assert "已為您找到" in msg or "找到" in msg
    assert "82993" in msg and "82994" in msg
