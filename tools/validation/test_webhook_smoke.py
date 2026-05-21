"""HTTP-level smoke test for the LINE webhook FastAPI app.

Asserts:
  * valid signature + valid event → orchestrator.handle_user_message runs once
  * duplicate event (same line_message_id) → orchestrator dedupes
  * invalid signature → endpoint returns 200 (LINE protocol) but does NOT
    invoke the orchestrator
  * empty / non-message event → orchestrator NOT invoked

No live DB, no live LINE, no live Teams. We monkey-patch
`orchestrator.handle_user_message` and `line_client.verify_signature` /
`message_log.claim_user_message` to make the dedupe path observable.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient


def _sign(secret: str, body: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), body, hashlib.sha256)
    return base64.b64encode(mac.digest()).decode("utf-8")


def _make_event(message_id: str, text: str, line_user_id: str) -> dict:
    return {
        "events": [{
            "type": "message",
            "source": {"userId": line_user_id, "type": "user"},
            "message": {"id": message_id, "type": "text", "text": text},
            "replyToken": "RT_FAKE",
            "timestamp": 1735689600000,
        }]
    }


def _run_pending_background_tasks(response):
    """fastapi.TestClient runs background tasks synchronously after the
    response is sent — tests don't need to do anything special. We expose
    this helper for clarity."""
    # TestClient already drains BackgroundTasks before returning to caller.
    # This function is a documentation hook.
    return response


@pytest.fixture
def captured_orchestrator(monkeypatch):
    """Patch orchestrator.handle_user_message to capture every call."""
    from cbas_linebot.api import bot_app
    from cbas_linebot.agent import orchestrator

    calls: list[dict] = []

    async def fake_handle(*, line_id, text, line_message_id=None):
        calls.append({"line_id": line_id, "text": text,
                      "line_message_id": line_message_id})

    monkeypatch.setattr(orchestrator, "handle_user_message", fake_handle)
    monkeypatch.setattr(bot_app.orchestrator, "handle_user_message", fake_handle)
    return calls


def test_health_endpoint():
    from cbas_linebot.api.bot_app import app
    with TestClient(app) as c:
        r = c.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_valid_event_invokes_orchestrator_once(monkeypatch, captured_orchestrator):
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.core.config import settings
    from cbas_linebot.integrations import line_client

    monkeypatch.setattr(settings, "line_channel_secret", "test_secret")
    monkeypatch.setattr(settings, "line_verify_signature", True)

    body_obj = _make_event("m_smoke_1", "買 36913 8張 122.65", "U_SMOKE_1")
    body = json.dumps(body_obj).encode("utf-8")
    sig = _sign("test_secret", body)

    with TestClient(app) as c:
        r = c.post("/webhook/line-bot", content=body,
                   headers={"X-Line-Signature": sig,
                            "Content-Type": "application/json"})
    assert r.status_code == 200
    assert len(captured_orchestrator) == 1
    assert captured_orchestrator[0] == {
        "line_id": "U_SMOKE_1",
        "text": "買 36913 8張 122.65",
        "line_message_id": "m_smoke_1",
    }


def test_invalid_signature_skips_orchestrator(monkeypatch, captured_orchestrator):
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.core.config import settings

    monkeypatch.setattr(settings, "line_channel_secret", "test_secret")
    monkeypatch.setattr(settings, "line_verify_signature", True)

    body = json.dumps(_make_event("m_smoke_bad", "hi", "U_BAD")).encode("utf-8")

    with TestClient(app) as c:
        r = c.post("/webhook/line-bot", content=body,
                   headers={"X-Line-Signature": "WRONG_SIG_BASE64",
                            "Content-Type": "application/json"})
    # LINE webhook protocol: still 200 so LINE doesn't retry — but no work.
    assert r.status_code == 200
    assert captured_orchestrator == [], (
        "invalid signature must NOT reach the orchestrator"
    )


def test_non_message_event_skipped(monkeypatch, captured_orchestrator):
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.core.config import settings

    monkeypatch.setattr(settings, "line_channel_secret", "test_secret")
    monkeypatch.setattr(settings, "line_verify_signature", True)

    body_obj = {"events": [{"type": "follow",
                            "source": {"userId": "U_FOLLOW"}}]}
    body = json.dumps(body_obj).encode("utf-8")
    sig = _sign("test_secret", body)

    with TestClient(app) as c:
        r = c.post("/webhook/line-bot", content=body,
                   headers={"X-Line-Signature": sig,
                            "Content-Type": "application/json"})
    assert r.status_code == 200
    assert captured_orchestrator == []


def test_non_text_message_skipped(monkeypatch, captured_orchestrator):
    """A sticker/image event must not trigger handle_user_message — the
    orchestrator only handles text messages."""
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.core.config import settings

    monkeypatch.setattr(settings, "line_channel_secret", "test_secret")
    monkeypatch.setattr(settings, "line_verify_signature", True)

    body_obj = {"events": [{
        "type": "message",
        "source": {"userId": "U_STK"},
        "message": {"id": "m_stk", "type": "sticker", "packageId": "1"},
    }]}
    body = json.dumps(body_obj).encode("utf-8")
    sig = _sign("test_secret", body)

    with TestClient(app) as c:
        r = c.post("/webhook/line-bot", content=body,
                   headers={"X-Line-Signature": sig,
                            "Content-Type": "application/json"})
    assert r.status_code == 200
    assert captured_orchestrator == []


def test_duplicate_event_dedupes_at_orchestrator_layer(monkeypatch):
    """Send the SAME line_message_id twice. Stub `claim_user_message` so
    the second delivery returns duplicate=True; assert the orchestrator
    short-circuits and dispatch is called exactly once."""
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.agent import orchestrator
    from cbas_linebot.core.config import settings
    from cbas_linebot.storage.repos import message_log, task as task_repo

    monkeypatch.setattr(settings, "line_channel_secret", "test_secret")
    monkeypatch.setattr(settings, "line_verify_signature", True)

    claim_calls = {"n": 0}
    dispatch_calls: list[dict] = []
    classify_calls: list[dict] = []

    async def fake_claim(**kwargs):
        claim_calls["n"] += 1
        return ((1, False) if claim_calls["n"] == 1 else (None, True))

    async def fake_attach(*args, **kwargs): return None
    async def fake_insert(**kwargs): return 1
    async def fake_resolve(line_id):
        return {"line_id": line_id, "bound": True,
                "cusid": "E_DRYRUN", "cusname": "DRY"}
    async def fake_get_or_create(line_id, cusid): return 7
    async def fake_summary(line_id): return None
    async def fake_state(line_id): return (7, {})
    async def fake_update(task_id, **kwargs): return None

    async def fake_classify(**kwargs):
        from cbas_linebot.intents import IntentResult, Intent
        classify_calls.append(kwargs)
        return IntentResult(intent=Intent.UNCLEAR, confidence="low")

    async def fake_dispatch(**kwargs):
        dispatch_calls.append(kwargs)

    monkeypatch.setattr(message_log, "claim_user_message", fake_claim)
    monkeypatch.setattr(message_log, "attach_context", fake_attach)
    monkeypatch.setattr(message_log, "insert", fake_insert)
    monkeypatch.setattr(orchestrator, "_resolve_customer", fake_resolve)
    monkeypatch.setattr(orchestrator, "_get_or_create_active_task",
                        fake_get_or_create)
    monkeypatch.setattr(orchestrator, "_active_task_summary", fake_summary)
    monkeypatch.setattr(task_repo, "get_active_state", fake_state)
    monkeypatch.setattr(task_repo, "update", fake_update)
    monkeypatch.setattr(orchestrator, "classify_message", fake_classify)
    monkeypatch.setattr(orchestrator, "dispatch", fake_dispatch)

    body_obj = _make_event("m_dup_smoke", "hello", "U_SMOKE_DUP")
    body = json.dumps(body_obj).encode("utf-8")
    sig = _sign("test_secret", body)

    with TestClient(app) as c:
        r1 = c.post("/webhook/line-bot", content=body,
                    headers={"X-Line-Signature": sig,
                             "Content-Type": "application/json"})
        r2 = c.post("/webhook/line-bot", content=body,
                    headers={"X-Line-Signature": sig,
                             "Content-Type": "application/json"})
    assert r1.status_code == 200 and r2.status_code == 200
    assert claim_calls["n"] == 2, "claim called both times (DB is the gate)"
    assert len(classify_calls) == 1, "duplicate must NOT classify"
    assert len(dispatch_calls) == 1, "duplicate must NOT dispatch"


def test_signature_disabled_means_pass_through(monkeypatch, captured_orchestrator):
    """When line_verify_signature=False, signature is not checked.
    Useful for local dev only — verify path still reaches orchestrator."""
    from cbas_linebot.api.bot_app import app
    from cbas_linebot.core.config import settings

    monkeypatch.setattr(settings, "line_verify_signature", False)
    monkeypatch.setattr(settings, "line_channel_secret", "")

    body = json.dumps(
        _make_event("m_dev", "hi", "U_DEV")
    ).encode("utf-8")

    with TestClient(app) as c:
        r = c.post("/webhook/line-bot", content=body,
                   headers={"Content-Type": "application/json"})
    assert r.status_code == 200
    assert len(captured_orchestrator) == 1


def test_signature_helper_rejects_when_secret_missing(monkeypatch):
    """If verify_signature is on but the secret is unset, verify_signature
    must return False (do NOT default to True / accept-all)."""
    from cbas_linebot.core.config import settings
    from cbas_linebot.integrations import line_client

    monkeypatch.setattr(settings, "line_verify_signature", True)
    monkeypatch.setattr(settings, "line_channel_secret", "")

    assert line_client.verify_signature(b"any", "any-sig") is False
