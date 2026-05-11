from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_exact_code_missing_qty_price_asks_only_qty_and_price(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    monkeypatch.setattr(settings, "csv_output_path", str(tmp_path / "csv" / "uat"))
    pushed: list[str] = []
    states: list[dict] = []

    async def fake_find(q):
        if q == "50097":
            return {"code": "50097", "name": "榮剛七"}
        return None

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(task_id, *, state=None, **kwargs):
        if state is not None:
            states.append(state)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)

    await order_handler.handle(
        intent=IntentResult(
            intent=Intent.ORDER,
            confidence="high",
            security_code="50097",
            security_name="",
            bs="S",
            quantity=0,
            price=0,
        ),
        line_id="U_X",
        text="賣出 50097",
        cusid="A123456789",
        cusname="測試一",
        task_id=77,
        line_message_id="m_exact_missing_qty_price",
    )

    assert pushed == ["請問您要賣出「榮剛七 (50097)」幾張、價格多少？例如：20張@110"]
    assert states[-1]["order"]["security_code"] == "50097"
    assert states[-1]["order"]["security_name"] == "榮剛七"
    assert states[-1]["order"]["missing_fields"] == ["張數", "價格"]


@pytest.mark.asyncio
async def test_slot_fill_exact_code_asks_final_confirmation_before_csv(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import message_log, task as task_repo

    csv_dir = tmp_path / "csv" / "uat"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))
    pushed: list[str] = []
    states: list[dict] = []

    async def fake_find(q):
        if q == "50097":
            return {"code": "50097", "name": "榮剛七"}
        return None

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(task_id, *, state=None, **kwargs):
        if state is not None:
            states.append(state)

    async def fake_close(*args, **kwargs):
        pass

    async def fake_prior(line_message_id):
        return None

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "generated_order_for_message", fake_prior)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    initial_state = {
        "order": {
            "security_code": "50097",
            "security_name": "榮剛七",
            "bs": "S",
            "quantity": 0,
            "price": 0,
            "missing_fields": ["張數", "價格"],
            "pending_slot_fill": True,
        }
    }

    await order_handler.continue_slot_fill(
        text="20張@110",
        line_id="U_X",
        cusid="A123456789",
        cusname="測試一",
        task_id=77,
        state=initial_state,
        line_message_id="m_fill_qty_price",
    )

    assert list(csv_dir.glob("*.csv")) == []
    assert pushed == [
        "已為您找到 1 檔對應的可轉債：\n"
        "請問您是要 賣出 「榮剛七 (50097)」 20 張 @ 110.0 嗎？\n"
        "請回覆「是」確認，或回覆其他完整代號 / 名稱。"
    ]
    assert states[-1]["order"]["pending_confirmation"] is True
    assert states[-1]["order"]["fuzzy_candidates"] == [{"code": "50097", "name": "榮剛七"}]


@pytest.mark.asyncio
async def test_yes_after_exact_final_confirmation_generates_csv(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import message_log, task as task_repo

    csv_dir = tmp_path / "csv" / "uat"
    monkeypatch.setattr(settings, "csv_output_path", str(csv_dir))
    pushed: list[str] = []
    closed: list[str] = []

    async def fake_find(q):
        if q == "50097":
            return {"code": "50097", "name": "榮剛七"}
        return None

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(*args, **kwargs):
        pass

    async def fake_close(task_id, *, status):
        closed.append(status)

    async def fake_prior(line_message_id):
        return None

    async def fake_order_log(**kwargs):
        return 1

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "generated_order_for_message", fake_prior)
    monkeypatch.setattr(order_repo, "insert_order_log", fake_order_log)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await order_handler.continue_confirmation(
        text="是",
        line_id="U_X",
        cusid="A123456789",
        cusname="測試一",
        task_id=77,
        state={
            "order": {
                "bs": "S",
                "quantity": 20,
                "price": 110.0,
                "fuzzy_candidates": [{"code": "50097", "name": "榮剛七"}],
                "pending_confirmation": True,
            }
        },
        line_message_id="m_confirm_yes",
    )

    assert pushed == []
    assert len(list(csv_dir.glob("*.csv"))) == 1
    assert closed == ["done"]


@pytest.mark.asyncio
async def test_buyao_after_final_confirmation_cancels_order(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.storage.repos import message_log, task as task_repo

    monkeypatch.setattr(settings, "csv_output_path", str(tmp_path / "csv" / "uat"))
    pushed: list[str] = []
    closed: list[str] = []

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(*args, **kwargs):
        pass

    async def fake_close(task_id, *, status):
        closed.append(status)

    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(task_repo, "close", fake_close)

    await order_handler.continue_confirmation(
        text="不要",
        line_id="U_X",
        cusid="A123456789",
        cusname="測試一",
        task_id=77,
        state={
            "order": {
                "bs": "B",
                "quantity": 10,
                "price": 120.0,
                "fuzzy_candidates": [{"code": "82711", "name": "宇瞻一"}],
                "pending_confirmation": True,
            }
        },
        line_message_id="m_confirm_buyao",
    )

    assert pushed == ["已取消這筆委託，需要重新下單請再傳一次完整資訊（例如：買 36913 8張 122.65）。"]
    assert list((tmp_path / "csv" / "uat").glob("*.csv")) == []
    assert closed == ["cancelled"]


@pytest.mark.asyncio
async def test_name_only_order_with_single_candidate_asks_qty_price_after_resolving_cb(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.intents import Intent, IntentResult
    from cbas_linebot.storage.repos import message_log, task as task_repo

    monkeypatch.setattr(settings, "csv_output_path", str(tmp_path / "csv" / "uat"))
    pushed: list[str] = []
    states: list[dict] = []
    fuzzy_queries: list[str] = []

    async def fake_find(q):
        return None

    async def fake_fuzzy(q, limit=5):
        fuzzy_queries.append(q)
        return [{"code": "82711", "name": "宇瞻一"}]

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(task_id, *, state=None, **kwargs):
        if state is not None:
            states.append(state)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)

    await order_handler.handle(
        intent=IntentResult(
            intent=Intent.ORDER,
            confidence="high",
            security_code="",
            security_name="宇瞻",
            bs="B",
            quantity=0,
            price=0,
        ),
        line_id="U_X",
        text="我要買宇瞻",
        cusid="A123456789",
        cusname="測試一",
        task_id=78,
        line_message_id="m_name_only",
    )

    assert fuzzy_queries == ["宇瞻"]
    assert pushed == [
        "已為您找到 1 檔對應的可轉債：宇瞻一 (82711)。\n"
        "請問您要買進「宇瞻一 (82711)」幾張、價格多少？例如：20張@110"
    ]
    assert states[-1]["order"]["pending_slot_fill"] is True
    assert states[-1]["order"]["security_code"] == "82711"
    assert states[-1]["order"]["security_name"] == "宇瞻一"
    assert states[-1]["order"]["quantity"] == 0
    assert states[-1]["order"]["price"] == 0


@pytest.mark.asyncio
async def test_pending_single_target_accepts_new_order_text_and_switches_candidates(monkeypatch, tmp_path):
    from cbas_linebot.core.config import settings
    from cbas_linebot.features.order import handler as order_handler
    from cbas_linebot.features.order import repo as order_repo
    from cbas_linebot.storage.repos import message_log, task as task_repo

    monkeypatch.setattr(settings, "csv_output_path", str(tmp_path / "csv" / "uat"))
    pushed: list[str] = []
    states: list[dict] = []
    fuzzy_queries: list[str] = []

    async def fake_find(q):
        return None

    async def fake_fuzzy(q, limit=5):
        fuzzy_queries.append(q)
        if q == "辛耘":
            return [{"code": "35831", "name": "辛耘一"}, {"code": "35832", "name": "辛耘二"}]
        return []

    async def fake_push(line_id, text):
        pushed.append(text)

    async def fake_insert(**kwargs):
        return 1

    async def fake_update(task_id, *, state=None, **kwargs):
        if state is not None:
            states.append(state)

    monkeypatch.setattr(order_repo, "find_by_code", fake_find)
    monkeypatch.setattr(order_repo, "fuzzy_search_cb", fake_fuzzy)
    monkeypatch.setattr(order_handler.line_client, "push_text", fake_push)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(order_handler.message_log, "insert", fake_insert)
    monkeypatch.setattr(task_repo, "update", fake_update)

    await order_handler.continue_confirmation(
        text="我要賣辛耘",
        line_id="U_X",
        cusid="A123456789",
        cusname="測試一",
        task_id=79,
        state={
            "order": {
                "bs": "S",
                "quantity": 0,
                "price": 0.0,
                "fuzzy_query": "宇瞻",
                "fuzzy_candidates": [{"code": "82711", "name": "宇瞻一"}],
                "pending_confirmation": True,
            }
        },
        line_message_id="m_switch_target",
    )

    assert fuzzy_queries == ["辛耘"]
    assert pushed == [
        "已為您找到 2 檔可能對應的可轉債，請先確認您要 賣出 的標的：\n"
        "  1. 辛耘一 (35831)\n"
        "  2. 辛耘二 (35832)\n"
        "請回覆編號 (1-2)，或直接傳完整代號。"
    ]
    assert states[-1]["order"]["fuzzy_candidates"][0]["name"] == "辛耘一"
    assert states[-1]["order"]["bs"] == "S"
    assert states[-1]["order"]["quantity"] == 0
    assert states[-1]["order"]["price"] == 0
