"""Smoke test: every Intent has a handler reachable via the router."""

from __future__ import annotations

from cbas_linebot.intents import Intent
from cbas_linebot.intents.router import _DISPATCH


def test_every_intent_has_a_handler():
    missing = set(Intent) - set(_DISPATCH.keys())
    assert not missing, f"intents without handler: {missing}"


def test_every_handler_is_callable():
    for intent, fn in _DISPATCH.items():
        assert callable(fn), f"{intent} → {fn} not callable"
