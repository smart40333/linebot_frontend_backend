"""Regression tests for the three UAT-round-1 bug fixes (2026-05-06).

  Bug 1 — `_parse_isolated_slots` could not extract price from a reply
          like "10張@145" when both qty and price were missing, because
          the integer-fallback guard treated qty-still-missing as a hard
          block. Fix relaxed the guard to accept the leftover integer
          when a 張-marker was already consumed.

  Bug 2 — `continue_confirmation` locked the conversation to
          是/否/編號/代號 once a Task was on `pending_confirmation`.
          A reply like "5張" intended to correct quantity was answered
          with "沒讀懂您的回覆". Fix added a slot-update branch that
          merges new bs/qty/price into the existing candidate(s) and
          re-asks instead of bouncing the customer.

  Bug 3 — `_verify_and_bind_or_queue` queued already-bound customers
          into Pending_Identify whenever they re-sent name+email. Fix
          short-circuits with a "您已綁定" reply when the
          (CUSNAME, Email) row's LineID equals the current LineID.
"""

from __future__ import annotations

import pytest

from cbas_linebot.features.order.handler import _parse_isolated_slots


# ─── Bug 1 — slot-fill price extraction ──────────────────────────────────

def test_bug1_zhang_at_price_both_missing():
    """The actual UAT failure: '10張@145' with qty AND price missing."""
    out = _parse_isolated_slots("10張@145", missing=["quantity", "price"])
    assert out.get("quantity") == 10
    assert out.get("price") == 145.0


def test_bug1_zhang_then_integer_price():
    """Same shape, no @ separator: '10張 145' must also work."""
    out = _parse_isolated_slots("10張 145", missing=["quantity", "price"])
    assert out.get("quantity") == 10
    assert out.get("price") == 145.0


def test_bug1_bare_integer_when_only_qty_missing():
    """Counter-test: if only qty is missing and reply is bare integer
    with no 張 marker, treat as qty (not price)."""
    out = _parse_isolated_slots("8", missing=["quantity"])
    assert out.get("quantity") == 8
    assert "price" not in out


def test_bug1_bare_integer_with_both_missing_remains_ambiguous():
    """Counter-test: bare '8' with qty+price both missing AND no 張
    is genuinely ambiguous → no price, no qty (cannot decide)."""
    out = _parse_isolated_slots("8", missing=["quantity", "price"])
    assert "price" not in out
    # qty also can't be safely extracted from a bare digit when price
    # was on the missing list (existing logic) — preserves this guard.
    assert "quantity" not in out


def test_bug1_existing_decimal_price_still_works():
    out = _parse_isolated_slots("122.65", missing=["price"])
    assert out.get("price") == 122.65


def test_bug1_existing_zhang_only_with_price_missing():
    """8張 with only price missing → no price (existing behavior)."""
    out = _parse_isolated_slots("8張", missing=["price"])
    assert "price" not in out
    assert "quantity" not in out


# ─── Bug 2 — continue_confirmation slot-update branch ────────────────────

@pytest.mark.asyncio
async def test_bug2_zhang_only_reply_updates_qty(monkeypatch):
    """User said '5張' to correct qty during pending confirmation.
    Bot must re-ask with qty=5, NOT push '沒讀懂'."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import task as task_repo

    pushes: list[str] = []
    saved: list[dict] = []

    async def fake_find(q): return None
    async def fake_fuzzy(q, limit=5): return []  # raw '5張' won't fuzzy-match a CB

    async def fake_push_log(*, line_id, cusid, cusname, text, task_id):
        pushes.append(text)

    async def fake_save(*, task_id, side, qty, price, candidates,
                        original_query, line_message_id):
        saved.append({"side": side, "qty": qty, "price": price,
                      "candidates": candidates})

    async def fake_update(task_id, **kwargs): return None

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler, "_record_internal_reply", fake_push_log)
    monkeypatch.setattr(order_handler, "_save_pending_confirmation", fake_save)
    monkeypatch.setattr(task_repo, "update", fake_update)

    state = {
        "order": {
            "bs": "S", "quantity": 1, "price": 189.0,
            "fuzzy_query": "群聯三",
            "fuzzy_candidates": [{"code": "82993", "name": "群聯三"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="5張", line_id="U_X", cusid="E001", cusname=None,
        task_id=42, state=state, line_message_id="m_qty_correct",
    )

    assert pushes, "bot should have re-asked, not stayed silent"
    assert "沒讀懂" not in pushes[0], (
        f"slot update must not produce '沒讀懂', got {pushes[0]!r}"
    )
    assert "5" in pushes[0] and "群聯三" in pushes[0]
    assert saved and saved[0]["qty"] == 5 and saved[0]["price"] == 189.0
    assert saved[0]["side"] == "S"


@pytest.mark.asyncio
async def test_bug2_full_resentence_updates_all_slots(monkeypatch):
    """User retyped '群聯三 賣出 189 3張'. The slot-update branch must
    extract bs=S, qty=3, price=189 and re-ask with those values."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import task as task_repo

    pushes: list[str] = []
    saved: list[dict] = []

    async def fake_find(q): return None
    async def fake_fuzzy(q, limit=5): return []   # whole sentence won't match
    async def fake_push_log(*, line_id, cusid, cusname, text, task_id):
        pushes.append(text)
    async def fake_save(*, task_id, side, qty, price, candidates,
                        original_query, line_message_id):
        saved.append({"side": side, "qty": qty, "price": price})
    async def fake_update(task_id, **kwargs): return None

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler, "_record_internal_reply", fake_push_log)
    monkeypatch.setattr(order_handler, "_save_pending_confirmation", fake_save)
    monkeypatch.setattr(task_repo, "update", fake_update)

    state = {
        "order": {
            "bs": "S", "quantity": 1, "price": 189.0,
            "fuzzy_query": "群聯三",
            "fuzzy_candidates": [{"code": "82993", "name": "群聯三"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="賣出 3張 189", line_id="U_X", cusid="E001", cusname=None,
        task_id=42, state=state, line_message_id="m_full",
    )

    assert pushes and "沒讀懂" not in pushes[0]
    assert saved and saved[0]["qty"] == 3 and saved[0]["price"] == 189.0
    assert saved[0]["side"] == "S"


@pytest.mark.asyncio
async def test_bug2_yes_path_still_works(monkeypatch):
    """Regression — the slot-update branch must NOT intercept '是'."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import task as task_repo

    captured: list[dict] = []

    async def fake_find(q): return None
    async def fake_fuzzy(q, limit=5): return []
    async def fake_handle(**kwargs): captured.append(kwargs)
    async def fake_update(task_id, **kwargs): return None

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler, "handle", fake_handle)
    monkeypatch.setattr(task_repo, "update", fake_update)

    state = {
        "order": {
            "bs": "B", "quantity": 8, "price": 122.65,
            "fuzzy_query": "宇瞻",
            "fuzzy_candidates": [{"code": "82711", "name": "宇瞻一"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="是", line_id="U_X", cusid="E001", cusname=None,
        task_id=42, state=state, line_message_id="m_yes",
    )
    assert captured, "'是' must still proceed to handle()"
    assert captured[0]["intent"].security_code == "82711"


# ─── Bug 3 — identity already-bound short-circuit ────────────────────────

@pytest.mark.asyncio
async def test_bug3_already_bound_short_circuits(monkeypatch):
    """When (CUSNAME, Email) is already bound to THIS LineID, the
    intake must NOT insert a new Pending row, must reply '已綁定',
    and must close the Task as 'done'."""
    from cbas_linebot.features.identity import intake, notifications, repo
    from cbas_linebot.integrations import admin_client
    from cbas_linebot.storage.repos import task as task_repo

    LID = "U_X"

    async def fake_get_by_line_id(line_id):
        # UAT round-4: already-bound is detected by LineID, not by
        # (Name, Email). Whatever the customer typed, if this LineID
        # already has a CUSID, we short-circuit.
        return {"CUSID": "A123456789", "CUSNAME": "測試一",
                "LineID": line_id, "Email": "test1@abc.com"}

    async def fake_find_by_name_email(n, e):
        return [{"CUSID": "A123456789", "CUSNAME": "測試一",
                 "LineID": LID, "Email": "test1@abc.com"}]

    async def fake_pending_get(line_id): return None

    pending_inserts: list[tuple] = []

    async def fake_pending_insert(line_id, name, email, original_text):
        pending_inserts.append((line_id, name, email))
        return -1

    pushes: list[str] = []

    async def fake_already(*, line_id, cusid, cusname):
        pushes.append(f"already_bound:{cusid}:{cusname}")
        return True

    async def fake_pending_msg(*, line_id, name):
        pushes.append(f"pending:{name}")
        return True

    fed: list[tuple] = []
    fired: list[tuple] = []

    def fake_notify_feed(c, m): fed.append((c, m))
    def fake_fire(path, payload): fired.append((path, payload))
    def fake_notify_pending(_): pass

    closes: list[tuple] = []
    updates: list[dict] = []

    async def fake_update(task_id, **kw): updates.append({"id": task_id, **kw})
    async def fake_close(task_id, status="done"): closes.append((task_id, status))

    monkeypatch.setattr(repo, "get_by_line_id", fake_get_by_line_id)
    monkeypatch.setattr(repo, "pending_get", fake_pending_get)
    monkeypatch.setattr(repo, "find_by_name_email", fake_find_by_name_email)
    monkeypatch.setattr(repo, "pending_insert", fake_pending_insert)
    monkeypatch.setattr(notifications, "push_already_bound", fake_already)
    monkeypatch.setattr(notifications, "push_bind_pending", fake_pending_msg)
    monkeypatch.setattr(admin_client, "notify_feed", fake_notify_feed)
    monkeypatch.setattr(admin_client, "fire", fake_fire)
    monkeypatch.setattr(admin_client, "notify_pending", fake_notify_pending)
    monkeypatch.setattr(intake.admin_client, "notify_feed", fake_notify_feed)
    monkeypatch.setattr(intake.admin_client, "fire", fake_fire)
    monkeypatch.setattr(intake.admin_client, "notify_pending",
                        fake_notify_pending)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    result = await intake._verify_and_bind_or_queue(
        line_id=LID, name="測試一", email="test1@abc.com",
        original_text="測試一 test1@abc.com", task_id=99,
    )

    assert result["already_bound"] is True
    assert result["cusid"] == "A123456789"
    assert pending_inserts == [], "must NOT insert into Pending_Identify"
    assert any(p.startswith("already_bound:") for p in pushes)
    assert not any(p.startswith("pending:") for p in pushes)
    assert any(c == "BIND-DUP" for c, _ in fed)
    assert any(p == "/internal/notify/unbound/drop" for p, _ in fired), (
        "should signal admin to drop this LineID from the unbound queue"
    )
    assert (99, "done") in closes


@pytest.mark.asyncio
async def test_bug3_unbound_path_still_queues(monkeypatch):
    """Regression — when (Name, Email) doesn't match anything, the
    classic Pending queue path still runs (no false short-circuit)."""
    from cbas_linebot.features.identity import intake, notifications, repo
    from cbas_linebot.integrations import admin_client
    from cbas_linebot.storage.repos import task as task_repo

    async def fake_find(n, e): return []  # no candidates
    async def fake_pending_insert(line_id, name, email, txt): return 7

    pushes: list[str] = []

    async def fake_already(*, line_id, cusid, cusname):
        pushes.append("already")
        return True

    async def fake_pending_msg(*, line_id, name):
        pushes.append("pending")
        return True

    def fake_feed(c, m): pass
    def fake_fire(p, payload): pass
    def fake_pending(_): pass

    async def fake_update(task_id, **kw): return None
    async def fake_close(task_id, status="done"): pass

    monkeypatch.setattr(repo, "find_by_name_email", fake_find)
    monkeypatch.setattr(repo, "pending_insert", fake_pending_insert)
    monkeypatch.setattr(notifications, "push_already_bound", fake_already)
    monkeypatch.setattr(notifications, "push_bind_pending", fake_pending_msg)
    monkeypatch.setattr(admin_client, "notify_feed", fake_feed)
    monkeypatch.setattr(admin_client, "fire", fake_fire)
    monkeypatch.setattr(admin_client, "notify_pending", fake_pending)
    monkeypatch.setattr(intake.admin_client, "notify_feed", fake_feed)
    monkeypatch.setattr(intake.admin_client, "fire", fake_fire)
    monkeypatch.setattr(intake.admin_client, "notify_pending", fake_pending)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    result = await intake._verify_and_bind_or_queue(
        line_id="U_NEW", name="新人", email="new@example.com",
        original_text="新人 new@example.com", task_id=100,
    )

    assert result.get("queued") is True
    assert result.get("pending_id") == 7
    assert "pending" in pushes
    assert "already" not in pushes


@pytest.mark.asyncio
async def test_bug3_already_bound_to_someone_else_queues(monkeypatch):
    """Edge case: (Name, Email) row is bound to a DIFFERENT LineID.
    That's a conflict — should still go to Pending (not short-circuit
    'already bound', because the customer at this LineID is NOT bound)."""
    from cbas_linebot.features.identity import intake, notifications, repo
    from cbas_linebot.integrations import admin_client
    from cbas_linebot.storage.repos import task as task_repo

    async def fake_find(n, e):
        return [{"CUSID": "A111", "CUSNAME": "甲",
                 "LineID": "U_OTHER", "Email": "x@y.z"}]
    async def fake_pending_insert(*a, **k): return 8

    pushes: list[str] = []

    async def fake_already(**k): pushes.append("already"); return True
    async def fake_pending_msg(**k): pushes.append("pending"); return True

    def _noop(*a, **k): pass
    async def _au(*a, **k): pass

    monkeypatch.setattr(repo, "find_by_name_email", fake_find)
    monkeypatch.setattr(repo, "pending_insert", fake_pending_insert)
    monkeypatch.setattr(notifications, "push_already_bound", fake_already)
    monkeypatch.setattr(notifications, "push_bind_pending", fake_pending_msg)
    monkeypatch.setattr(admin_client, "notify_feed", _noop)
    monkeypatch.setattr(admin_client, "fire", _noop)
    monkeypatch.setattr(admin_client, "notify_pending", _noop)
    monkeypatch.setattr(intake.admin_client, "notify_feed", _noop)
    monkeypatch.setattr(intake.admin_client, "fire", _noop)
    monkeypatch.setattr(intake.admin_client, "notify_pending", _noop)
    monkeypatch.setattr(task_repo, "update", _au)
    monkeypatch.setattr(task_repo, "close", _au)

    result = await intake._verify_and_bind_or_queue(
        line_id="U_ME", name="甲", email="x@y.z",
        original_text="甲 x@y.z", task_id=101,
    )
    # The other LineID owns the row → unbound_rows is empty → queued.
    assert result.get("queued") is True
    assert "pending" in pushes
    assert "already" not in pushes
