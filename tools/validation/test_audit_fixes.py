"""Regression tests for audit-driven correctness fixes (2026-05-06).

These tests are deliberately self-contained and DB-free so CI can run them
quickly. Anything requiring SQL Server / OpenAI lives in scripts/env_check
and the dry-run script instead.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from cbas_linebot.features.order.handler import (
    _atomic_write_csv,
    _atomic_write_with_collision_retry,
    CONFIRM_NO_TOKENS,
    CONFIRM_YES_TOKENS,
)


# ─── Fix #1 — exclusive-create CSV write ─────────────────────────────────

def test_atomic_write_creates_file(tmp_path: Path):
    p = tmp_path / "abc.csv"
    _atomic_write_csv(p, "hello", encoding="utf-8")
    assert p.read_text(encoding="utf-8") == "hello"


def test_atomic_write_refuses_to_overwrite(tmp_path: Path):
    p = tmp_path / "abc.csv"
    p.write_text("ORIGINAL", encoding="utf-8")
    with pytest.raises(FileExistsError):
        _atomic_write_csv(p, "NEW", encoding="utf-8")
    assert p.read_text(encoding="utf-8") == "ORIGINAL"


def test_atomic_write_no_tempfile_leftovers(tmp_path: Path):
    """New impl creates the target directly via O_CREAT|O_EXCL — there must
    be NO `.csvtmp_*` leftovers, ever."""
    p = tmp_path / "abc.csv"
    p.write_text("X", encoding="utf-8")
    with pytest.raises(FileExistsError):
        _atomic_write_csv(p, "Y", encoding="utf-8")
    leftovers = [f for f in tmp_path.iterdir() if f.name.startswith(".csvtmp_")]
    assert leftovers == []


def test_collision_retry_uses_base_when_free(tmp_path: Path):
    p = _atomic_write_with_collision_retry(tmp_path, "E123", "11553", "x", "utf-8")
    assert p.name == "E123_11553.csv"


def test_collision_retry_appends_counter(tmp_path: Path):
    p1 = _atomic_write_with_collision_retry(tmp_path, "E123", "11553", "1", "utf-8")
    p2 = _atomic_write_with_collision_retry(tmp_path, "E123", "11553", "2", "utf-8")
    p3 = _atomic_write_with_collision_retry(tmp_path, "E123", "11553", "3", "utf-8")
    assert p1.name == "E123_11553.csv"
    assert p2.name == "E123_11553_2.csv"
    assert p3.name == "E123_11553_3.csv"
    assert p1.read_text(encoding="utf-8") == "1"
    assert p2.read_text(encoding="utf-8") == "2"
    assert p3.read_text(encoding="utf-8") == "3"


def test_concurrent_same_target_only_one_winner(tmp_path: Path):
    """Race: 32 threads write to the same path. Exactly one must win."""
    import concurrent.futures
    target = tmp_path / "race.csv"
    bodies = [f"writer-{i}" for i in range(32)]

    def attempt(i: int) -> str | None:
        try:
            _atomic_write_csv(target, bodies[i], encoding="utf-8")
            return bodies[i]
        except FileExistsError:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(attempt, range(32)))

    winners = [r for r in results if r is not None]
    assert len(winners) == 1, f"expected exactly 1 winner, got {len(winners)}"
    assert target.read_text(encoding="utf-8") == winners[0]


def test_concurrent_collision_retry_all_succeed(tmp_path: Path):
    """16 threads call collision-retry with same (cusid,tail). Each must
    end up at a distinct path, none overwritten."""
    import concurrent.futures
    N = 16

    def attempt(i: int) -> Path:
        return _atomic_write_with_collision_retry(
            tmp_path, "E999", "11553", f"row-{i}", "utf-8",
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=N) as pool:
        paths = list(pool.map(attempt, range(N)))

    assert len({p.name for p in paths}) == N
    for p in paths:
        assert p.exists()


# ─── Fix #4 — Task state machine: terminal-only close ────────────────────

def test_close_rejects_non_terminal_status():
    """close() must refuse waiting_user / active so callers can't accidentally
    set ClosedAt on an in-progress task."""
    from cbas_linebot.storage.repos.task import _close

    with pytest.raises(ValueError):
        # We never actually hit the DB — the validator runs first.
        _close(task_id=-1, status="waiting_user")
    with pytest.raises(ValueError):
        _close(task_id=-1, status="active")


def test_update_rejects_terminal_status():
    """update() must refuse done / handoff / cancelled / failed."""
    from cbas_linebot.storage.repos.task import _update

    for s in ("done", "handoff", "cancelled", "failed"):
        with pytest.raises(ValueError):
            _update(task_id=-1, status=s)


def test_create_rejects_terminal_initial_status():
    from cbas_linebot.storage.repos.task import _create

    with pytest.raises(ValueError):
        _create(line_id="X", cusid=None, task_type="order", status="done")


def test_status_set_partition():
    """Sanity check: in-progress and terminal sets are disjoint and complete."""
    from cbas_linebot.storage.repos.task import (
        IN_PROGRESS_STATUSES, TERMINAL_STATUSES, ALLOWED_STATUSES,
    )
    assert IN_PROGRESS_STATUSES.isdisjoint(TERMINAL_STATUSES)
    assert IN_PROGRESS_STATUSES | TERMINAL_STATUSES == ALLOWED_STATUSES
    assert "waiting_user" in IN_PROGRESS_STATUSES
    assert "done" in TERMINAL_STATUSES


# ─── P0.6 — confirmation token sets are sane ────────────────────────────

def test_confirm_yes_no_tokens_disjoint():
    assert CONFIRM_YES_TOKENS.isdisjoint(CONFIRM_NO_TOKENS)


def test_confirm_yes_includes_basic_chinese():
    assert "是" in CONFIRM_YES_TOKENS
    assert "確認" in CONFIRM_YES_TOKENS


def test_confirm_no_includes_basic_chinese():
    assert "否" in CONFIRM_NO_TOKENS
    assert "取消" in CONFIRM_NO_TOKENS


# ─── P0.5 — Teams URL missing must report failure (not success) ─────────

@pytest.mark.asyncio
async def test_teams_relay_returns_false_when_url_missing(monkeypatch):
    from cbas_linebot.core import config
    from cbas_linebot.integrations import teams_client

    monkeypatch.setattr(config.settings, "teams_relay_url", "")
    ok, response = await teams_client.relay({"hello": "world"})
    assert ok is False
    assert response == "no_url_configured"


# ─── Smoke — handler signatures accept line_message_id ─────────────────

# ─── Fix #3 — slot-fill isolated-value parser ───────────────────────────

from cbas_linebot.features.order.handler import _parse_isolated_slots


def test_slot_fill_price_only_reply():
    """Prior turn: 買 36913 8張. Missing=['price']. Reply: '122.65'."""
    out = _parse_isolated_slots("122.65", missing=["price"])
    assert out.get("price") == 122.65
    assert "quantity" not in out
    assert "bs" not in out


def test_slot_fill_qty_and_price_reply():
    """Prior turn: 買 36913. Missing=['quantity','price']. Reply: '8張 122.65'."""
    out = _parse_isolated_slots("8張 122.65", missing=["quantity", "price"])
    assert out.get("quantity") == 8
    assert out.get("price") == 122.65


def test_slot_fill_bs_only_reply():
    """Prior turn: 36913 8張 122.65. Missing=['bs']. Reply: '買'."""
    out = _parse_isolated_slots("買", missing=["bs"])
    assert out.get("bs") == "B"
    assert "quantity" not in out
    assert "price" not in out


def test_slot_fill_sell_token():
    out = _parse_isolated_slots("賣", missing=["bs"])
    assert out.get("bs") == "S"


def test_slot_fill_qty_with_zhang_when_only_price_missing():
    """Reply '8張' but only price was missing — qty is NOT in missing list,
    so we should not pull qty in (the merge step would already have it)."""
    out = _parse_isolated_slots("8張", missing=["price"])
    assert "quantity" not in out
    # No price either — '8張' has no decimal point.
    assert "price" not in out


def test_slot_fill_empty_reply_returns_empty():
    assert _parse_isolated_slots("", missing=["price"]) == {}
    assert _parse_isolated_slots("   ", missing=["bs"]) == {}


# ─── Fix #6 — continue_confirmation falls back to fuzzy on full name ────

@pytest.mark.asyncio
async def test_continue_confirmation_fuzzy_on_full_name(monkeypatch):
    """Customer answered the confirmation prompt with a CB name (not code).
    find_by_code should miss; continue_confirmation must then run
    fuzzy_search_cb on the typed name and re-ask."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo

    pushes: list[str] = []
    saved_state: list[dict] = []

    async def fake_find_by_code(q):
        return None  # exact lookup misses → forces fuzzy fallback

    async def fake_fuzzy(q, limit=5):
        return [{"code": "36913", "name": "聯華食36913"}]

    async def fake_push_and_log(*, line_id, cusid, cusname, text, task_id):
        pushes.append(text)

    async def fake_save_pending(*, task_id, side, qty, price,
                                candidates, original_query, line_message_id):
        saved_state.append({
            "candidates": candidates,
            "original_query": original_query,
            "side": side, "qty": qty, "price": price,
        })

    monkeypatch.setattr(order_repo, "find_by_code", fake_find_by_code)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler, "_record_internal_reply", fake_push_and_log)
    monkeypatch.setattr(order_handler, "_save_pending_confirmation",
                        fake_save_pending)

    state = {
        "order": {
            "bs": "B", "quantity": 8, "price": 122.65,
            "fuzzy_query": "聯食",
            "fuzzy_candidates": [
                {"code": "11111", "name": "X1"},
                {"code": "22222", "name": "X2"},
            ],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="聯華食可轉債", line_id="U_X", cusid="E001", cusname=None,
        task_id=1, state=state, line_message_id="m1",
    )

    assert pushes, "should have re-asked the customer"
    assert "聯華食36913" in pushes[0] or "36913" in pushes[0]
    assert saved_state and saved_state[0]["candidates"][0]["code"] == "36913"
    assert saved_state[0]["original_query"] == "聯華食可轉債"


@pytest.mark.asyncio
async def test_continue_confirmation_yes_still_works(monkeypatch):
    """Regression — '是' on a single-candidate state must NOT trigger fuzzy
    fallback; it should accept the candidate."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo

    fuzzy_calls: list[str] = []

    async def fake_fuzzy(q, limit=5):
        fuzzy_calls.append(q)
        return []

    async def fake_find_by_code(q):
        return None

    captured: list[object] = []

    async def fake_handle(**kwargs):
        captured.append(kwargs)

    async def fake_update(task_id, **kwargs):
        return None

    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_repo, "find_by_code", fake_find_by_code)
    monkeypatch.setattr(order_handler, "handle", fake_handle)
    monkeypatch.setattr(order_handler.task_repo, "update", fake_update)

    state = {
        "order": {
            "bs": "B", "quantity": 8, "price": 122.65,
            "fuzzy_query": "聯食",
            "fuzzy_candidates": [{"code": "36913", "name": "聯華食36913"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="是", line_id="U_X", cusid="E001", cusname=None,
        task_id=1, state=state, line_message_id="m2",
    )
    assert fuzzy_calls == [], "'是' must not trigger fuzzy_search_cb"
    assert captured, "handle() should have been re-entered with confirmed CB"
    intent = captured[0]["intent"]
    assert intent.security_code == "36913"


# ─── Fix #2 (round 2) — dedupe is the FIRST action, no side effects ────

@pytest.mark.asyncio
async def test_duplicate_webhook_short_circuits_before_side_effects(monkeypatch):
    """A duplicate LINE webhook (same line_message_id as an earlier event)
    must NOT call _resolve_customer, _get_or_create_active_task, or
    dispatch — those would trigger admin notify / Task creation /
    classifier / handler side effects."""
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.storage.repos import message_log

    calls: dict[str, int] = {
        "claim": 0, "resolve": 0, "get_or_create_task": 0,
        "classify": 0, "dispatch": 0, "attach_context": 0,
        "task_update": 0, "insert": 0,
    }

    async def fake_claim(**kwargs):
        calls["claim"] += 1
        # second invocation → duplicate
        return (None, True) if calls["claim"] >= 2 else (42, False)

    async def fake_resolve(line_id):
        calls["resolve"] += 1
        return {"line_id": line_id, "bound": True,
                "cusid": "E001", "cusname": "Test"}

    async def fake_get_or_create_task(line_id, cusid):
        calls["get_or_create_task"] += 1
        return 99

    async def fake_classify(**kwargs):
        calls["classify"] += 1
        from cbas_linebot.intents import IntentResult, Intent
        return IntentResult(intent=Intent.UNCLEAR, confidence="low")

    async def fake_dispatch(**kwargs):
        calls["dispatch"] += 1

    async def fake_attach(message_id, **kwargs):
        calls["attach_context"] += 1

    async def fake_task_update(task_id, **kwargs):
        calls["task_update"] += 1

    async def fake_insert(**kwargs):
        calls["insert"] += 1
        return 1

    async def fake_active_summary(line_id):
        return None

    async def fake_get_active_state(line_id):
        return (99, {})

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(orchestrator, "_resolve_customer", fake_resolve)
    monkeypatch.setattr(orchestrator, "_get_or_create_active_task",
                        fake_get_or_create_task)
    monkeypatch.setattr(orchestrator, "_active_task_summary",
                        fake_active_summary)
    monkeypatch.setattr(orchestrator, "classify_message", fake_classify)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)
    monkeypatch.setattr(orchestrator.task_repo, "update", fake_task_update)
    monkeypatch.setattr(orchestrator.task_repo, "get_active_state",
                        fake_get_active_state)

    # First webhook — wins the claim, full pipeline runs.
    await orchestrator.handle_user_message(
        line_id="U_X", text="買 36913 8張 122.65", line_message_id="m_first",
    )
    assert calls["claim"] == 1
    assert calls["resolve"] == 1
    assert calls["get_or_create_task"] == 1
    assert calls["classify"] == 1
    assert calls["dispatch"] == 1
    assert calls["attach_context"] == 1, (
        "claim row should be backfilled with cusid/cusname/task_id"
    )

    # Second webhook with the SAME line_message_id — must short-circuit.
    await orchestrator.handle_user_message(
        line_id="U_X", text="買 36913 8張 122.65", line_message_id="m_first",
    )
    assert calls["claim"] == 2, "claim should still be called (DB is the gate)"
    # The critical assertion — none of these should have advanced.
    assert calls["resolve"] == 1, (
        "duplicate must NOT resolve_customer (would trigger admin notify "
        "for unbound users)"
    )
    assert calls["get_or_create_task"] == 1, (
        "duplicate must NOT create or fetch a Task"
    )
    assert calls["classify"] == 1, "duplicate must NOT call classifier"
    assert calls["dispatch"] == 1, "duplicate must NOT dispatch a handler"
    assert calls["attach_context"] == 1, (
        "duplicate has no claim row to backfill"
    )
    assert calls["task_update"] == 2, "duplicate must NOT update Task after first-pass bookkeeping"


@pytest.mark.asyncio
async def test_no_line_message_id_skips_claim_and_uses_insert(monkeypatch):
    """Internal/test paths with line_message_id=None have nothing to
    dedupe on — `claim_user_message` must be skipped and a normal
    `insert` used after the customer resolves."""
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.storage.repos import message_log

    calls = {"claim": 0, "insert": 0, "attach_context": 0}

    async def fake_claim(**kwargs):
        calls["claim"] += 1
        return (None, False)

    async def fake_insert(**kwargs):
        calls["insert"] += 1
        return 1

    async def fake_attach(message_id, **kwargs):
        calls["attach_context"] += 1

    async def fake_resolve(line_id):
        return {"line_id": line_id, "bound": True,
                "cusid": "E001", "cusname": "Test"}

    async def fake_get_or_create_task(line_id, cusid): return 1
    async def fake_active_summary(line_id): return None
    async def fake_get_active_state(line_id): return (1, {})
    async def fake_task_update(task_id, **kwargs): return None

    async def fake_classify(**kwargs):
        from cbas_linebot.intents import IntentResult, Intent
        return IntentResult(intent=Intent.UNCLEAR, confidence="low")

    async def fake_dispatch(**kwargs): return None

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(orchestrator, "_resolve_customer", fake_resolve)
    monkeypatch.setattr(orchestrator, "_get_or_create_active_task",
                        fake_get_or_create_task)
    monkeypatch.setattr(orchestrator, "_active_task_summary",
                        fake_active_summary)
    monkeypatch.setattr(orchestrator, "classify_message", fake_classify)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)
    monkeypatch.setattr(orchestrator.task_repo, "update", fake_task_update)
    monkeypatch.setattr(orchestrator.task_repo, "get_active_state",
                        fake_get_active_state)

    await orchestrator.handle_user_message(
        line_id="U_X", text="hi", line_message_id=None,
    )
    assert calls["claim"] == 0, "no line_message_id → no claim"
    assert calls["insert"] == 1, "should fall back to a normal insert"
    assert calls["attach_context"] == 0


def test_all_handlers_accept_line_message_id():
    """P0.1 plumbing — every per-feature handler must accept line_message_id
    so the orchestrator can pass it through."""
    import inspect
    from cbas_linebot.features.faq.handler import handle as faq_handle
    from cbas_linebot.features.identity.handler import handle as id_handle
    from cbas_linebot.features.order.handler import handle as order_handle
    from cbas_linebot.features.quota.handler import handle as quota_handle
    from cbas_linebot.features.settlement.handler import handle as settle_handle
    from cbas_linebot.features.unclear.handler import handle as unclear_handle

    for fn in (faq_handle, id_handle, order_handle, quota_handle,
               settle_handle, unclear_handle):
        params = inspect.signature(fn).parameters
        assert "line_message_id" in params, f"{fn.__module__}.{fn.__name__} missing line_message_id"
