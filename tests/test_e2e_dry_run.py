"""E2E dry-run scenarios — mock LINE / mock Teams, no live DB.

Validates the P0/P1 audit fixes under flows that approximate real LINE
webhook traffic. Every external boundary is monkey-patched:

  * line_client.push_text              → captured into a list
  * teams_client.relay                 → forced success / failure
  * MessageLog / Task / OrderLog repos → in-memory fakes
  * search_faq / search_history        → controlled returns
  * openai_client.chat                 → canned response
  * settings.csv_output_path           → tmp_path / "csv" / "dry_run"

Scenarios (mapped to user request A-G):
    A. Duplicate LINE retry
    B. Order all-in-one        (CSV produced, NO customer push)
    C. Order multi-turn        (slot-fill merge over two turns)
    D. Fuzzy CB confirmation   (no exact match → ask, no premature CSV)
    E. FAQ approved-only       (search_history MUST NOT be called)
    F. Settlement Teams        (success → "已轉達"; failure → softer reply)
    G. CB_Info freshness       (env_check has the guard; logical assert here)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest


# ─── Shared mock infra ────────────────────────────────────────────────────


class FakeStore:
    """Captures every boundary call so tests can assert side-effect counts."""

    def __init__(self) -> None:
        self.pushes: list[tuple[str, str]] = []
        self.message_log: list[dict] = []
        self.task_updates: list[dict] = []
        self.task_closes: list[tuple[int, str]] = []
        self.tasks_created: list[dict] = []
        self.order_logs: list[dict] = []
        self.handoffs: list[dict] = []
        self.relays: list[dict] = []
        self.relay_marks: list[tuple[int, str, str | None]] = []
        self.history_search_calls: list[Any] = []
        self.admin_notify_unbound: list[tuple[str, str]] = []
        self.admin_notify_feed: list[tuple[str, str]] = []

    def push(self, line_id: str, text: str) -> None:
        self.pushes.append((line_id, text))

    @property
    def push_texts(self) -> list[str]:
        return [t for _, t in self.pushes]


def install_orchestrator_mocks(
    monkeypatch: pytest.MonkeyPatch,
    store: FakeStore,
    *,
    bound: bool = True,
    cusid: str = "E_DRYRUN",
    cusname: str = "DRY_RUN_TEST",
    claim_returns: list[tuple[int | None, bool]] | None = None,
    active_state: tuple[int | None, dict] = (1001, {}),
) -> None:
    """Patch every collaborator orchestrator.handle_user_message touches.

    `claim_returns` lets tests script the (msg_id, duplicate) sequence per
    invocation — defaults to one fresh claim ID per call, never duplicate.
    """
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.storage.repos import message_log, task as task_repo

    counter = {"claim": 0, "msg": 0}

    async def fake_claim(**kwargs):
        counter["claim"] += 1
        if claim_returns and counter["claim"] <= len(claim_returns):
            return claim_returns[counter["claim"] - 1]
        counter["msg"] += 1
        return (counter["msg"], False)

    async def fake_attach(message_id, **kwargs):
        store.message_log.append(
            {"action": "attach_context", "id": message_id, **kwargs}
        )

    async def fake_insert(**kwargs):
        counter["msg"] += 1
        store.message_log.append({"action": "insert", "id": counter["msg"], **kwargs})
        return counter["msg"]

    async def fake_resolve(line_id):
        return {
            "line_id": line_id, "bound": bound,
            "cusid": cusid if bound else None,
            "cusname": cusname if bound else "",
            "display_name": "DRY_RUN_DISPLAY",
        }

    async def fake_get_or_create_task(line_id, _cusid):
        store.tasks_created.append({"line_id": line_id, "cusid": _cusid})
        return active_state[0]

    async def fake_active_summary(line_id):
        return None

    async def fake_get_active_state(line_id):
        return active_state

    async def fake_task_update(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})

    async def fake_task_close(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(orchestrator, "_resolve_customer", fake_resolve)
    monkeypatch.setattr(
        orchestrator, "_get_or_create_active_task", fake_get_or_create_task
    )
    monkeypatch.setattr(orchestrator, "_active_task_summary", fake_active_summary)
    monkeypatch.setattr(task_repo, "update", fake_task_update)
    monkeypatch.setattr(task_repo, "close", fake_task_close)
    monkeypatch.setattr(task_repo, "get_active_state", fake_get_active_state)


def install_line_client_mock(monkeypatch: pytest.MonkeyPatch, store: FakeStore) -> None:
    from cbas_linebot.integrations import line_client
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.settlement import handler as settlement_handler
    from cbas_linebot.features.faq import handler as faq_handler
    from cbas_linebot.features.unclear import handler as unclear_handler

    async def fake_push(line_id, text):
        store.push(line_id, text)

    # The handlers reference line_client by attribute access through the
    # integrations module; monkeypatching the source attribute is enough.
    monkeypatch.setattr(line_client, "push_text", fake_push)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(settlement_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(faq_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(unclear_handler.line_client, "push_text", fake_push)


def install_order_repo_mock(
    monkeypatch: pytest.MonkeyPatch,
    store: FakeStore,
    *,
    cb_lookup: dict[str, dict] | None = None,
    fuzzy_results: list[dict] | None = None,
    prior_orders: dict[str, dict] | None = None,
) -> None:
    from cbas_linebot.features.order import repo as order_repo

    cb_lookup = cb_lookup or {}
    fuzzy_results = fuzzy_results or []
    prior_orders = prior_orders or {}

    async def fake_find_by_code(code):
        return cb_lookup.get(code)

    async def fake_fuzzy(query, limit=5):
        return list(fuzzy_results)

    async def fake_insert_order_log(**kwargs):
        store.order_logs.append(kwargs)
        return len(store.order_logs)

    async def fake_generated(line_message_id):
        return prior_orders.get(line_message_id)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find_by_code)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_repo, "insert_order_log", fake_insert_order_log)
    monkeypatch.setattr(
        order_repo, "generated_order_for_message", fake_generated
    )


def install_settlement_mock(
    monkeypatch: pytest.MonkeyPatch,
    store: FakeStore,
    *,
    relay_ok: bool,
    relay_response: str = "",
) -> None:
    from cbas_linebot.features.settlement import handler as settlement_handler
    from cbas_linebot.features.settlement import repo as settle_repo
    from cbas_linebot.integrations import teams_client, admin_client
    from cbas_linebot.storage.repos import handoff_log, message_log

    async def fake_insert(**kwargs):
        store.relays.append(kwargs)
        return len(store.relays)

    async def fake_mark_sent(relay_id, response=None):
        store.relay_marks.append((relay_id, "sent", response))

    async def fake_mark_failed(relay_id, response=None):
        store.relay_marks.append((relay_id, "failed", response))

    async def fake_relay(payload):
        return (relay_ok, relay_response or ("ok" if relay_ok else "failed"))

    async def fake_handoff(**kwargs):
        store.handoffs.append(kwargs)
        return len(store.handoffs)

    async def fake_msglog(**kwargs):
        store.message_log.append({"action": "insert", **kwargs})
        return len(store.message_log)

    def fake_notify_feed(category, msg):
        store.admin_notify_feed.append((category, msg))

    monkeypatch.setattr(settle_repo, "insert", fake_insert)
    monkeypatch.setattr(settle_repo, "mark_sent", fake_mark_sent)
    monkeypatch.setattr(settle_repo, "mark_failed", fake_mark_failed)
    monkeypatch.setattr(teams_client, "relay", fake_relay)
    monkeypatch.setattr(settlement_handler.teams_client, "relay", fake_relay)
    monkeypatch.setattr(handoff_log, "insert", fake_handoff)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(admin_client, "notify_feed", fake_notify_feed)
    monkeypatch.setattr(
        settlement_handler.admin_client, "notify_feed", fake_notify_feed
    )


# ─── Scenario A: Duplicate LINE retry ────────────────────────────────────

@pytest.mark.asyncio
async def test_A_duplicate_line_retry_zero_side_effects(monkeypatch, tmp_path):
    """Same line_message_id sent twice → second delivery touches NOTHING.

    Asserts: classify, dispatch, resolve, task creation, and order CSV all
    run exactly ONCE across both deliveries.
    """
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.intents import Intent, IntentResult

    store = FakeStore()
    install_orchestrator_mocks(
        monkeypatch, store,
        claim_returns=[(101, False), (None, True)],
    )
    install_line_client_mock(monkeypatch, store)

    classify_calls = []
    dispatch_calls = []

    async def fake_classify(**kwargs):
        classify_calls.append(kwargs)
        return IntentResult(intent=Intent.UNCLEAR, confidence="low")

    async def fake_dispatch(**kwargs):
        dispatch_calls.append(kwargs)

    monkeypatch.setattr(orchestrator, "classify_message", fake_classify)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)

    # Two webhooks with the SAME line_message_id.
    await orchestrator.handle_user_message(
        line_id="U_DRY_A", text="買 36913 8張 122.65", line_message_id="m_dup_A",
    )
    await orchestrator.handle_user_message(
        line_id="U_DRY_A", text="買 36913 8張 122.65", line_message_id="m_dup_A",
    )

    assert len(classify_calls) == 1, "classifier ran for duplicate"
    assert len(dispatch_calls) == 1, "dispatcher ran for duplicate"
    assert len(store.tasks_created) == 1, "task created for duplicate"
    assert len(store.task_updates) == 1, "task updated for duplicate"
    assert len(store.pushes) == 0, "duplicate triggered an outbound push"


# ─── Scenario B: Order all-in-one ────────────────────────────────────────

@pytest.mark.asyncio
async def test_B_order_all_in_one_csv_then_no_customer_push(
    monkeypatch, tmp_path
):
    """買 36913 8張 122.65 → exactly one CSV file, OrderLog 'generated', and
    NO outbound LINE push (middle-office owns the customer notification)."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_order_repo_mock(
        monkeypatch, store,
        cb_lookup={"36913": {"code": "36913", "name": "聯華食36913"}},
    )

    csv_dir = tmp_path / "csv" / "dry_run"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    async def fake_msglog(**kwargs):
        store.message_log.append({"action": "insert", **kwargs})
        return len(store.message_log)

    async def fake_update(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})

    async def fake_close(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    intent = IntentResult(
        intent=Intent.ORDER, confidence="high",
        security_code="36913", security_name="",
        bs="B", quantity=8, price=122.65,
    )
    await order_handler.handle(
        intent=intent, line_id="U_DRY_B", text="買 36913 8張 122.65",
        cusid="E_DRYRUN", cusname="DRY", task_id=2002,
        line_message_id="m_dry_B_1",
    )

    csv_files = list(csv_dir.glob("*.csv"))
    assert csv_files == [], "all-in-one exact-code order must ask final confirmation before CSV"
    assert store.order_logs == []
    assert len(store.push_texts) == 1
    assert "請問您是要 買進" in store.push_texts[0]
    assert "聯華食36913 (36913)" in store.push_texts[0]

    pending_state = [u["state"] for u in store.task_updates if u.get("state")][-1]
    await order_handler.continue_confirmation(
        text="是", line_id="U_DRY_B", cusid="E_DRYRUN", cusname="DRY",
        task_id=2002, state=pending_state, line_message_id="m_dry_B_2",
    )

    csv_files = list(csv_dir.glob("*.csv"))
    assert len(csv_files) == 1, f"expected exactly 1 CSV after yes, got {csv_files}"
    body = csv_files[0].read_text(encoding="cp950")
    assert "E_DRYRUN" in body and "36913" in body and "122.65" in body
    assert body.endswith("END")

    assert len(store.order_logs) == 1
    assert store.order_logs[0]["status"] == "generated"

    forbidden = ["已下單", "已送出委託", "委託成功", "下單成功", "已轉達", "CSV"]
    for t in store.push_texts:
        for tok in forbidden:
            assert tok not in t, f"order path leaked forbidden customer push: {t!r}"
    assert any(s == (2002, "done") for s in store.task_closes)


@pytest.mark.asyncio
async def test_B_order_idempotent_on_replayed_message_id(
    monkeypatch, tmp_path,
):
    """Same line_message_id replayed at the order-handler layer (after dedupe
    short-circuit fails for any reason) must NOT produce a second CSV."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_order_repo_mock(
        monkeypatch, store,
        cb_lookup={"36913": {"code": "36913", "name": "聯華食"}},
        prior_orders={"m_replay": {"OrderLogID": 7, "Status": "generated"}},
    )

    csv_dir = tmp_path / "csv" / "dry_run"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    async def fake(**kwargs): return 1
    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})
    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "insert", fake)
    monkeypatch.setattr(order_handler.message_log, "insert", fake)
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    intent = IntentResult(
        intent=Intent.ORDER, confidence="high",
        security_code="36913", bs="B", quantity=8, price=122.65,
    )
    await order_handler.handle(
        intent=intent, line_id="U_DRY_B2", text="買 36913 8張 122.65",
        cusid="E_DRYRUN", cusname="DRY", task_id=2003,
        line_message_id="m_replay",
    )

    assert list(csv_dir.glob("*.csv")) == [], (
        "replay must NOT generate a second CSV"
    )
    assert store.order_logs == [], "no new OrderLog row on replay"


# ─── Scenario C: Order multi-turn slot fill ──────────────────────────────

@pytest.mark.asyncio
async def test_C_multi_turn_slot_fill_persists_then_completes(
    monkeypatch, tmp_path,
):
    """Turn 1 (買 36913 8張) → state stored, NO CSV.
    Turn 2 (122.65)         → merged, CSV produced exactly once."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_order_repo_mock(
        monkeypatch, store,
        cb_lookup={"36913": {"code": "36913", "name": "聯華食"}},
    )

    csv_dir = tmp_path / "csv" / "dry_run"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    persisted_state: dict[str, Any] = {}
    persisted_status: list[str] = []

    async def fake_msglog(**kwargs):
        store.message_log.append({"action": "insert", **kwargs})
        return 1

    async def fake_update(task_id, *, state=None, status=None, **kwargs):
        if state is not None:
            persisted_state.clear()
            persisted_state.update(state)
        if status is not None:
            persisted_status.append(status)
        store.task_updates.append({"task_id": task_id, "state": state,
                                   "status": status, **kwargs})

    async def fake_close(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    # Turn 1 — only buy + code + qty, missing price.
    turn1 = IntentResult(
        intent=Intent.ORDER, confidence="high",
        security_code="36913", bs="B", quantity=8, price=0.0,
    )
    await order_handler.handle(
        intent=turn1, line_id="U_DRY_C", text="買 36913 8張",
        cusid="E_DRYRUN", cusname="DRY", task_id=3003,
        line_message_id="m_C_t1",
    )

    assert list(csv_dir.glob("*.csv")) == [], "turn 1 must NOT write CSV"
    assert store.order_logs == [], "turn 1 must NOT insert OrderLog"
    assert "waiting_user" in persisted_status, (
        f"turn 1 must park task as waiting_user, statuses={persisted_status}"
    )
    order_state = persisted_state.get("order") or {}
    assert order_state.get("pending_slot_fill") is True
    assert "價格" in order_state.get("missing_fields", [])
    assert order_state.get("quantity") == 8
    assert order_state.get("security_code") == "36913"
    assert store.task_closes == [], (
        "task must NOT be closed mid slot-fill (would set ClosedAt early)"
    )

    # Turn 2 — slot-fill continuation with the price.
    state_for_turn2 = {"order": dict(order_state)}
    await order_handler.continue_slot_fill(
        text="122.65", line_id="U_DRY_C", cusid="E_DRYRUN", cusname="DRY",
        task_id=3003, state=state_for_turn2, line_message_id="m_C_t2",
    )

    csv_files = list(csv_dir.glob("*.csv"))
    assert csv_files == [], "turn 2 must ask final confirmation before CSV"
    confirm_state = dict(persisted_state)
    assert confirm_state.get("order", {}).get("pending_confirmation") is True
    assert store.push_texts[-1].startswith("已為您找到 1 檔對應的可轉債")

    await order_handler.continue_confirmation(
        text="是", line_id="U_DRY_C", cusid="E_DRYRUN", cusname="DRY",
        task_id=3003, state=confirm_state, line_message_id="m_C_t3",
    )

    csv_files = list(csv_dir.glob("*.csv"))
    assert len(csv_files) == 1, "turn 3 yes must produce exactly one CSV"
    body = csv_files[0].read_text(encoding="cp950")
    assert "36913" in body and "122.65" in body and "8" in body
    assert any(s == (3003, "done") for s in store.task_closes)


# ─── Scenario D: Fuzzy CB confirmation ───────────────────────────────────

@pytest.mark.asyncio
async def test_D_fuzzy_match_asks_first_no_premature_csv(
    monkeypatch, tmp_path,
):
    """A nickname/full-name like 「聯華食可轉債」 with all other slots present
    must NOT auto-pick a candidate. Bot asks; CSV is NOT generated."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_order_repo_mock(
        monkeypatch, store,
        cb_lookup={},  # exact lookup misses
        fuzzy_results=[{"code": "36913", "name": "聯華食36913"}],
    )

    csv_dir = tmp_path / "csv" / "dry_run"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    async def fake(**kwargs): return 1
    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})
    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "insert", fake)
    monkeypatch.setattr(order_handler.message_log, "insert", fake)
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    intent = IntentResult(
        intent=Intent.ORDER, confidence="medium",
        security_code="", security_name="聯華食可轉債",
        bs="B", quantity=8, price=122.65,
    )
    await order_handler.handle(
        intent=intent, line_id="U_DRY_D", text="買 聯華食可轉債 8張 122.65",
        cusid="E_DRYRUN", cusname="DRY", task_id=4004,
        line_message_id="m_D_1",
    )

    assert list(csv_dir.glob("*.csv")) == [], (
        "fuzzy match must NOT prematurely write CSV"
    )
    assert store.order_logs == [], "no OrderLog while awaiting confirm"
    assert any(
        "聯華食36913" in t or "36913" in t for t in store.push_texts
    ), f"bot must ask the customer to confirm, got: {store.push_texts}"
    assert store.task_closes == [], (
        "task must NOT close while awaiting confirmation"
    )


@pytest.mark.asyncio
async def test_D_confirmation_yes_then_csv(monkeypatch, tmp_path):
    """After the customer answers '是' to a single-candidate confirmation,
    the order CSV is finally generated."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_order_repo_mock(
        monkeypatch, store,
        cb_lookup={"36913": {"code": "36913", "name": "聯華食36913"}},
    )

    csv_dir = tmp_path / "csv" / "dry_run"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))

    async def fake(**kwargs): return 1
    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})
    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(message_log, "insert", fake)
    monkeypatch.setattr(order_handler.message_log, "insert", fake)
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    state = {
        "order": {
            "bs": "B", "quantity": 8, "price": 122.65,
            "fuzzy_query": "聯華食",
            "fuzzy_candidates": [{"code": "36913", "name": "聯華食36913"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="是", line_id="U_DRY_D2", cusid="E_DRYRUN", cusname="DRY",
        task_id=4005, state=state, line_message_id="m_D_2",
    )

    csv_files = list(csv_dir.glob("*.csv"))
    assert len(csv_files) == 1, "confirmation 是 must produce CSV"
    assert any(s == (4005, "done") for s in store.task_closes)


@pytest.mark.asyncio
async def test_D_new_name_replaces_candidates(monkeypatch, tmp_path):
    """Customer replies with a different name → fresh fuzzy_search_cb runs,
    new candidates persisted, NO CSV produced."""
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)

    fuzzy_calls: list[str] = []

    async def fake_find(q):
        return None  # nothing exact

    async def fake_fuzzy(q, limit=5):
        fuzzy_calls.append(q)
        return [{"code": "99999", "name": "新標的99999"}]

    async def fake_push_log(**kwargs):
        store.pushes.append((kwargs.get("line_id", ""), kwargs.get("text", "")))

    saved: list[dict] = []

    async def fake_save(*, task_id, side, qty, price, candidates,
                        original_query, line_message_id):
        saved.append({"candidates": candidates, "original_query": original_query})

    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler, "_push_and_log", fake_push_log)
    monkeypatch.setattr(order_handler, "_save_pending_confirmation", fake_save)
    monkeypatch.setattr(task_repo, "update", fake_u)

    state = {
        "order": {
            "bs": "B", "quantity": 8, "price": 122.65,
            "fuzzy_query": "聯食",
            "fuzzy_candidates": [{"code": "11111", "name": "舊候選"}],
            "pending_confirmation": True,
        }
    }
    await order_handler.continue_confirmation(
        text="統一企業可轉債", line_id="U_DRY_D3", cusid="E_DRYRUN",
        cusname="DRY", task_id=4006, state=state,
        line_message_id="m_D_3",
    )

    assert fuzzy_calls == ["統一企業可轉債"], (
        f"fuzzy_search_cb must be called with the new name, got {fuzzy_calls}"
    )
    assert saved and saved[0]["candidates"][0]["code"] == "99999"
    assert saved[0]["original_query"] == "統一企業可轉債"


# ─── Scenario E: FAQ approved-only — search_history must NOT be called ──

@pytest.mark.asyncio
async def test_E_faq_approved_high_score_answers(monkeypatch):
    """High-score FAQ match → answer phrased from FAQ, NEVER search_history."""
    from cbas_linebot.features.faq import handler as faq_handler
    from cbas_linebot.features.faq import search as faq_search
    from cbas_linebot.integrations import openai_client
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)

    async def fake_search_faq(q, top_k=1):
        return {"ok": True, "count": 1, "results": [{
            "faq_id": 1, "question": "如何下單？",
            "answer": "請於 LINE 傳「買 代號 張數 價格」即可。",
            "score": 0.92,
        }]}

    async def fake_search_history(*args, **kwargs):
        store.history_search_calls.append((args, kwargs))
        raise AssertionError(
            "FAQ handler MUST NOT call search_history for customer-facing answers"
        )

    async def fake_chat(**kwargs):
        return {"choices": [{"message": {"content": "請傳「買 代號 張數 價格」即可。"}}]}

    async def fake_msglog(**kwargs):
        store.message_log.append({"action": "insert", **kwargs}); return 1

    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})

    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(faq_handler, "search_faq", fake_search_faq)
    monkeypatch.setattr(faq_search, "search_history", fake_search_history)
    monkeypatch.setattr(openai_client, "chat", fake_chat)
    monkeypatch.setattr(faq_handler.openai_client, "chat", fake_chat)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(faq_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    await faq_handler.handle(
        intent=IntentResult(intent=Intent.CBAS_QA, confidence="high"),
        line_id="U_DRY_E", text="怎麼下單？",
        cusid="E_DRYRUN", cusname="DRY", task_id=5005,
    )

    assert store.history_search_calls == [], (
        "search_history must never be called for customer-facing answers"
    )
    assert any("買 代號 張數 價格" in t for t in store.push_texts)
    assert any(s == (5005, "done") for s in store.task_closes)


@pytest.mark.asyncio
async def test_E_faq_low_score_handsoff_no_history_fallback(monkeypatch):
    """Low-score FAQ → handoff text. search_history MUST NOT be touched."""
    from cbas_linebot.features.faq import handler as faq_handler
    from cbas_linebot.features.faq import search as faq_search
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import handoff_log, message_log, task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)

    async def fake_search_faq(q, top_k=1):
        return {"ok": True, "count": 1, "results": [{
            "faq_id": 9, "question": "?", "answer": "?", "score": 0.31,
        }]}

    async def fake_search_history(*args, **kwargs):
        store.history_search_calls.append((args, kwargs))
        raise AssertionError("history must not be searched")

    async def fake_handoff(**kwargs):
        store.handoffs.append(kwargs); return 1

    async def fake_msglog(**kwargs):
        store.message_log.append({"action": "insert", **kwargs}); return 1

    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})

    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))

    monkeypatch.setattr(faq_handler, "search_faq", fake_search_faq)
    monkeypatch.setattr(faq_search, "search_history", fake_search_history)
    monkeypatch.setattr(handoff_log, "insert", fake_handoff)
    monkeypatch.setattr(faq_handler.handoff_log, "insert", fake_handoff)
    monkeypatch.setattr(message_log, "insert", fake_msglog)
    monkeypatch.setattr(faq_handler.message_log, "insert", fake_msglog)
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    await faq_handler.handle(
        intent=IntentResult(intent=Intent.SYSTEM_HELP, confidence="medium"),
        line_id="U_DRY_E2", text="某個邊緣問題",
        cusid="E_DRYRUN", cusname="DRY", task_id=5006,
    )

    assert store.history_search_calls == []
    assert store.handoffs and "low confidence" in store.handoffs[0]["reason"]
    assert any(
        "客服" in t or "專人" in t for t in store.push_texts
    ), f"handoff message expected, got {store.push_texts}"
    assert any(s == (5006, "handoff") for s in store.task_closes)


def test_E_faq_handler_does_not_import_search_history():
    """Static guard: faq.handler module must not bind `search_history`."""
    import importlib
    mod = importlib.import_module("cbas_linebot.features.faq.handler")
    assert not hasattr(mod, "search_history"), (
        "faq.handler must NOT import search_history (P0.4 invariant)"
    )


# ─── Scenario F: Settlement Teams success / failure ─────────────────────

@pytest.mark.asyncio
async def test_F_settlement_teams_success_pushes_relayed(monkeypatch):
    """Teams 2xx → push 「已轉達結算同仁…」."""
    from cbas_linebot.features.settlement import handler as settlement_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_settlement_mock(monkeypatch, store, relay_ok=True, relay_response="ok")

    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})
    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    await settlement_handler.handle(
        intent=IntentResult(intent=Intent.SETTLEMENT, confidence="high",
                            summary="ask about settlement amount"),
        line_id="U_DRY_F1", text="我明天要繳多少交割款",
        cusid="E_DRYRUN", cusname="DRY", task_id=6006,
    )

    assert store.relay_marks and store.relay_marks[0][1] == "sent"
    # REPLY_RELAYED uses 「已轉達」. Failure path uses 「無法完成」; they're
    # mutually exclusive so this assertion pinpoints the success wording.
    assert any("已轉達" in t for t in store.push_texts), (
        f"success path must push 已轉達, got {store.push_texts}"
    )
    assert store.handoffs == [], "success path must not handoff"
    assert any(s == (6006, "handoff") for s in store.task_closes)


@pytest.mark.asyncio
async def test_F_settlement_teams_failure_does_not_claim_relayed(monkeypatch):
    """Teams unreachable / no URL → push softer reply, NEVER claim
    「已轉達」, write a HandoffLog."""
    from cbas_linebot.features.settlement import handler as settlement_handler
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import task as task_repo

    store = FakeStore()
    install_line_client_mock(monkeypatch, store)
    install_settlement_mock(monkeypatch, store, relay_ok=False,
                             relay_response="no_url_configured")

    async def fake_u(task_id, **kwargs):
        store.task_updates.append({"task_id": task_id, **kwargs})
    async def fake_c(task_id, status="done"):
        store.task_closes.append((task_id, status))
    monkeypatch.setattr(task_repo, "update", fake_u)
    monkeypatch.setattr(task_repo, "close", fake_c)

    await settlement_handler.handle(
        intent=IntentResult(intent=Intent.SETTLEMENT, confidence="high",
                            summary="settlement question"),
        line_id="U_DRY_F2", text="交割款怎麼算",
        cusid="E_DRYRUN", cusname="DRY", task_id=6007,
    )

    assert store.relay_marks and store.relay_marks[0][1] == "failed"
    for t in store.push_texts:
        assert "已轉達" not in t and "已轉給" not in t, (
            f"failure path leaked 已轉達/已轉給 to customer: {t!r}"
        )
    assert any("無法完成" in t or "客服" in t for t in store.push_texts)
    assert store.handoffs, "failure path must record a HandoffLog"
    assert any(s == (6007, "handoff") for s in store.task_closes)


# ─── Scenario G: CB_Info freshness guard (smoke / structural) ───────────

def test_G_env_check_has_cb_info_freshness_function():
    """env_check must expose check_cb_info_freshness so the operator can
    confirm CB_Info is populated and not stale before live traffic."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_envcheck",
        Path(__file__).resolve().parents[1] / "scripts" / "env_check.py",
    )
    mod = importlib.util.module_from_spec(spec)
    # The module imports project deps lazily inside each function;
    # loading the module itself is enough to expose the function refs.
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    assert hasattr(mod, "check_cb_info_freshness"), (
        "env_check.py must define check_cb_info_freshness (P1.1 guard)"
    )
    assert hasattr(mod, "CB_INFO_STALE_DAYS")
    assert mod.CB_INFO_STALE_DAYS >= 1


def test_G_order_handler_consults_cb_repo_before_csv():
    """Order handler must call `repo.find_by_code` BEFORE writing CSV; the
    CB_Info table is the source of truth for which codes are tradeable."""
    import inspect
    from cbas_linebot.features.order import handler as order_handler
    src = inspect.getsource(order_handler.handle)
    # find_by_code is called for both the code branch and (when no code) the
    # name branch — proves CB_Info is consulted before any CSV write.
    assert "find_by_code" in src
    assert src.index("find_by_code") < src.index("_atomic_write_with_collision_retry")
