"""Shared validation-test compatibility hooks.

The production order handler currently records order prompts internally for
Admin review instead of pushing them to LINE. Older validation cases assert the
prompt text through mocked ``line_client.push_text`` captures. For validation
only, bridge ``_record_internal_reply`` to the mocked line-client sink so those
cases can continue to assert generated prompt wording without causing real LINE
side effects.
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def capture_order_internal_replies_as_test_pushes(monkeypatch):
    from cbas_linebot.features.order import handler as order_handler

    async def fake_record_internal_reply(*, line_id, cusid=None, cusname=None, text, task_id):
        # Capture generated wording through the existing test push sink.
        await order_handler.line_client.push_text(line_id, text)
        # Preserve the production-side audit effects expected by validation tests.
        await order_handler.message_log.insert(
            line_id=line_id, cusid=cusid, cusname=cusname,
            role="assistant", content=text, task_id=task_id,
        )
        await order_handler.task_repo.update(task_id, last_bot_text=text)

    monkeypatch.setattr(order_handler, "_record_internal_reply", fake_record_internal_reply)
