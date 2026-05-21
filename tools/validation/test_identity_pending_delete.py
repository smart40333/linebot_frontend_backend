from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_pending_delete_by_id_deletes_only_selected_row(monkeypatch):
    from cbas_linebot.features.identity import admin as identity_admin
    from cbas_linebot.features.identity import repo as identity_repo

    calls: list[int] = []
    broadcasts: list[dict] = []

    async def fake_pending_delete_by_id(pending_id: int) -> int:
        calls.append(pending_id)
        return 1

    async def fake_broadcast(payload: dict) -> None:
        broadcasts.append(payload)

    monkeypatch.setattr(identity_repo, "pending_delete_by_id", fake_pending_delete_by_id)
    monkeypatch.setattr(identity_admin.broadcaster, "broadcast", fake_broadcast)

    res = await identity_admin.delete_pending_by_id(12)

    assert res == {"ok": True, "rows_affected": 1, "pending_id": 12}
    assert calls == [12]
    assert broadcasts == [{"type": "pending"}]


def test_dashboard_pending_rows_have_per_item_delete_button():
    html = open("src/cbas_linebot/api/templates/dashboard.html", encoding="utf-8").read()

    assert "deletePending(" in html
    assert "刪除" in html
    assert "data-pending-delete" in html
    assert "/api/identity/pending/by-id/" in html
