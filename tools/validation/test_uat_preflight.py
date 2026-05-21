"""Unit tests for `scripts/uat_preflight.py`.

These tests build a fake `settings`-like object and pass it (plus a
controlled env mapping) into `run_checks` directly — no monkeypatching of
the real settings, no live `.env`, no DB / CSV writes.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


def _load_preflight():
    import sys
    spec = importlib.util.spec_from_file_location(
        "_uat_preflight",
        Path(__file__).resolve().parents[2] / "scripts" / "uat_preflight.py",
    )
    mod = importlib.util.module_from_spec(spec)
    # Register before exec so @dataclass can resolve cls.__module__.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _good_settings(**override) -> SimpleNamespace:
    """Baseline settings that, by themselves, produce verdict=GO/WARN."""
    project = Path(__file__).resolve().parents[2]
    base = dict(
        csv_output_path=str(project / "csv" / "uat"),
        line_verify_signature=True,
        bot_host="127.0.0.1",
        admin_host="127.0.0.1",
        line_channel_secret="x" * 32,
        line_channel_token="x" * 64,
        openai_api_key="sk-test-not-real",
        linebot_db_server="dbhost.invalid",
        linebot_db_user="botuser",
        linebot_db_password="pw",
        teams_relay_url="https://example.invalid/test",
    )
    base.update(override)
    return SimpleNamespace(**base)


def _verdict_for(rows, mod):
    return mod._verdict(rows)


# ─── CSV path classification ────────────────────────────────────────────

def test_csv_path_root_is_nogo():
    mod = _load_preflight()
    project = Path(__file__).resolve().parents[2]
    s = _good_settings(csv_output_path=str(project / "csv"))
    rows = mod.run_checks(s, env={})
    csv_row = next(r for r in rows if r.label == "csv_output_path")
    assert csv_row.level == "NOGO"
    assert "production csv root" in csv_row.detail
    assert _verdict_for(rows, mod) == "NOGO"


def test_csv_path_uat_subfolder_is_go():
    mod = _load_preflight()
    project = Path(__file__).resolve().parents[2]
    s = _good_settings(csv_output_path=str(project / "csv" / "uat"))
    rows = mod.run_checks(s, env={})
    csv_row = next(r for r in rows if r.label == "csv_output_path")
    assert csv_row.level == "GO"


def test_csv_path_without_marker_is_nogo():
    mod = _load_preflight()
    project = Path(__file__).resolve().parents[2]
    s = _good_settings(csv_output_path=str(project / "elsewhere"))
    rows = mod.run_checks(s, env={})
    csv_row = next(r for r in rows if r.label == "csv_output_path")
    assert csv_row.level == "NOGO"
    assert "uat/staging/test" in csv_row.detail


def test_csv_path_staging_is_accepted():
    mod = _load_preflight()
    s = _good_settings(csv_output_path="C:/somewhere/staging/csv")
    rows = mod.run_checks(s, env={})
    csv_row = next(r for r in rows if r.label == "csv_output_path")
    assert csv_row.level == "GO"


def test_csv_path_empty_is_nogo():
    mod = _load_preflight()
    s = _good_settings(csv_output_path="")
    rows = mod.run_checks(s, env={})
    csv_row = next(r for r in rows if r.label == "csv_output_path")
    assert csv_row.level == "NOGO"


# ─── LINE signature verification ────────────────────────────────────────

def test_line_verify_false_is_nogo():
    mod = _load_preflight()
    s = _good_settings(line_verify_signature=False)
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == "line_verify_signature")
    assert row.level == "NOGO"
    assert _verdict_for(rows, mod) == "NOGO"


def test_line_verify_true_is_go():
    mod = _load_preflight()
    s = _good_settings(line_verify_signature=True)
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == "line_verify_signature")
    assert row.level == "GO"


# ─── Host binding ───────────────────────────────────────────────────────

def test_non_local_host_without_override_is_nogo():
    mod = _load_preflight()
    s = _good_settings(bot_host="0.0.0.0")
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == "bot_host")
    assert row.level == "NOGO"


def test_non_local_host_with_override_is_warn():
    mod = _load_preflight()
    s = _good_settings(admin_host="10.1.2.3")
    rows = mod.run_checks(s, env={"UAT_ALLOW_NON_LOCAL_BIND": "1"})
    row = next(r for r in rows if r.label == "admin_host")
    assert row.level == "WARN"


def test_localhost_alias_accepted():
    mod = _load_preflight()
    s = _good_settings(bot_host="localhost", admin_host="localhost")
    rows = mod.run_checks(s, env={})
    bot = next(r for r in rows if r.label == "bot_host")
    adm = next(r for r in rows if r.label == "admin_host")
    assert bot.level == "GO" and adm.level == "GO"


def test_host_with_whitespace_accepted():
    """Trailing whitespace in `.env` (a common copy/paste hazard) must
    not flip a valid 127.0.0.1 into NOGO."""
    mod = _load_preflight()
    s = _good_settings(bot_host=" 127.0.0.1 ", admin_host="\t127.0.0.1\n")
    rows = mod.run_checks(s, env={})
    bot = next(r for r in rows if r.label == "bot_host")
    adm = next(r for r in rows if r.label == "admin_host")
    assert bot.level == "GO" and adm.level == "GO"


# ─── Required secrets present/missing ──────────────────────────────────

@pytest.mark.parametrize("missing", [
    "line_channel_secret", "line_channel_token", "openai_api_key",
    "linebot_db_server", "linebot_db_user", "linebot_db_password",
])
def test_missing_required_secret_is_nogo(missing):
    mod = _load_preflight()
    s = _good_settings(**{missing: ""})
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == missing)
    assert row.level == "NOGO"
    assert _verdict_for(rows, mod) == "NOGO"


# ─── Teams relay — empty must WARN, not NOGO ───────────────────────────

def test_teams_url_empty_is_warn_only():
    mod = _load_preflight()
    s = _good_settings(teams_relay_url="")
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == "teams_relay_url")
    assert row.level == "WARN", f"got {row.level}: {row.detail}"
    # Without other NOGOs, verdict should be WARN, not NOGO.
    assert _verdict_for(rows, mod) == "WARN"


def test_teams_url_set_is_go():
    mod = _load_preflight()
    s = _good_settings(teams_relay_url="https://teams.invalid/hook")
    rows = mod.run_checks(s, env={})
    row = next(r for r in rows if r.label == "teams_relay_url")
    assert row.level == "GO"


# ─── Secret redaction — values must NOT appear in output ───────────────

def test_secret_values_never_appear_in_check_details(capsys):
    mod = _load_preflight()
    secrets = {
        "line_channel_secret":  "SECRET_LINE_CHANNEL_VALUE_DO_NOT_LEAK",
        "line_channel_token":   "SECRET_LINE_TOKEN_VALUE_DO_NOT_LEAK",
        "openai_api_key":       "sk-SECRET_OPENAI_VALUE_DO_NOT_LEAK",
        "linebot_db_password":  "SECRET_DB_PASSWORD_VALUE_DO_NOT_LEAK",
        "teams_relay_url":      "https://teams.invalid/SECRET_HOOK_VALUE_DO_NOT_LEAK",
    }
    s = _good_settings(**secrets)
    rows = mod.run_checks(s, env={})

    # Format the same way main() would print it.
    formatted = mod._format(rows)
    print(formatted)
    captured = capsys.readouterr().out + formatted

    for name, value in secrets.items():
        assert value not in captured, (
            f"secret value for {name} leaked into preflight output"
        )

    # Required-secret rows should report only "set", never the value.
    for r in rows:
        if r.label in ("line_channel_secret", "line_channel_token",
                        "openai_api_key", "linebot_db_password"):
            assert r.detail == "set", (
                f"{r.label} detail should be 'set', got {r.detail!r}"
            )


# ─── Verdict aggregation ────────────────────────────────────────────────

def test_all_good_settings_yields_go():
    mod = _load_preflight()
    rows = mod.run_checks(_good_settings(), env={})
    assert _verdict_for(rows, mod) == "GO"


def test_any_nogo_overrides_warn():
    mod = _load_preflight()
    s = _good_settings(line_verify_signature=False, teams_relay_url="")
    rows = mod.run_checks(s, env={})
    assert _verdict_for(rows, mod) == "NOGO"


def test_main_exit_code_matches_verdict(monkeypatch, capsys):
    """Smoke: main() exits 1 on NOGO and 0 on GO/WARN. We swap settings
    via monkeypatch on the module so no .env / DB is touched."""
    mod = _load_preflight()

    monkeypatch.setattr(mod, "settings", _good_settings())
    rc_ok = mod.main()
    assert rc_ok == 0

    monkeypatch.setattr(
        mod, "settings", _good_settings(line_verify_signature=False),
    )
    rc_bad = mod.main()
    assert rc_bad == 1

    out = capsys.readouterr().out
    assert "Verdict:" in out
