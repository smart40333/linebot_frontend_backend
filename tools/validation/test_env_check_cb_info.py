"""Mocked-DB tests for `scripts/env_check.py::check_cb_info_freshness`.

Live DB is NOT touched — we patch `pyodbc.connect` to return a fake cursor
that yields the (count, last_update) tuple we want to test.

Cases:
  empty CB_Info  → returns False (FAIL)
  stale CB_Info  → returns True  (WARN, but does not block)
  fresh CB_Info  → returns True  (OK)
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest


def _load_env_check():
    spec = importlib.util.spec_from_file_location(
        "_envcheck",
        Path(__file__).resolve().parents[2] / "scripts" / "env_check.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _patch_pyodbc(monkeypatch, *, count: int, last: datetime | None):
    """Patch pyodbc.connect inside the env_check module so the freshness
    query returns the (count, last) tuple we hand it."""
    fake_cursor = MagicMock()
    fake_cursor.fetchone.return_value = (count, last)
    fake_conn = MagicMock()
    fake_conn.cursor.return_value = fake_cursor
    fake_conn.close.return_value = None

    fake_pyodbc = MagicMock()
    fake_pyodbc.connect.return_value = fake_conn
    monkeypatch.setitem(__import__("sys").modules, "pyodbc", fake_pyodbc)


@pytest.mark.asyncio
async def test_cb_info_empty_returns_fail(monkeypatch, capsys):
    env = _load_env_check()
    _patch_pyodbc(monkeypatch, count=0, last=None)
    ok = await env.check_cb_info_freshness()
    captured = capsys.readouterr().out
    assert ok is False, "empty CB_Info must FAIL the freshness check"
    assert "empty" in captured.lower() or "FAIL" in captured


@pytest.mark.asyncio
async def test_cb_info_stale_returns_warn_but_passes(monkeypatch, capsys):
    """> 7 days old → WARN (returns True so env_check doesn't block, but
    the [WARN] flag is printed for the operator)."""
    env = _load_env_check()
    stale = datetime.now() - timedelta(days=env.CB_INFO_STALE_DAYS + 3)
    _patch_pyodbc(monkeypatch, count=350, last=stale)
    ok = await env.check_cb_info_freshness()
    out = capsys.readouterr().out
    assert ok is True, "stale CB_Info still passes (WARN, not FAIL)"
    assert "WARN" in out and "stale" in out.lower()


@pytest.mark.asyncio
async def test_cb_info_fresh_returns_ok(monkeypatch, capsys):
    env = _load_env_check()
    fresh = datetime.now() - timedelta(hours=12)
    _patch_pyodbc(monkeypatch, count=376, last=fresh)
    ok = await env.check_cb_info_freshness()
    out = capsys.readouterr().out
    assert ok is True
    assert "OK" in out and "stale" not in out.lower()


@pytest.mark.asyncio
async def test_cb_info_query_error_returns_fail(monkeypatch, capsys):
    """A connection / query exception must FAIL closed, never default-accept."""
    env = _load_env_check()
    fake_pyodbc = MagicMock()
    fake_pyodbc.connect.side_effect = RuntimeError("DB unreachable")
    monkeypatch.setitem(
        __import__("sys").modules, "pyodbc", fake_pyodbc,
    )
    ok = await env.check_cb_info_freshness()
    out = capsys.readouterr().out
    assert ok is False
    assert "FAIL" in out
