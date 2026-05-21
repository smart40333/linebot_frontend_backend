"""Tests for `cbas_linebot.core.config_print` — proves secret values
NEVER appear in the rendered output."""

from __future__ import annotations

from types import SimpleNamespace

from cbas_linebot.core import config_print


SECRET_VALUES = {
    "line_channel_secret":  "SECRET_LINE_CHANNEL_DO_NOT_LEAK",
    "line_channel_token":   "SECRET_LINE_TOKEN_DO_NOT_LEAK",
    "openai_api_key":       "sk-SECRET_OPENAI_DO_NOT_LEAK",
    "linebot_db_password":  "SECRET_DB_PW_DO_NOT_LEAK",
    "teams_relay_url":      "https://teams.invalid/SECRET_HOOK_DO_NOT_LEAK",
}


def _settings_with_secrets(**override) -> SimpleNamespace:
    base = dict(
        env="staging",
        csv_output_path="D:/some/uat/path",
        line_verify_signature=True,
        line_channel_secret=SECRET_VALUES["line_channel_secret"],
        line_channel_token=SECRET_VALUES["line_channel_token"],
        openai_api_key=SECRET_VALUES["openai_api_key"],
        linebot_db_server="dbhost.invalid",
        linebot_db_user="dbuser",
        linebot_db_password=SECRET_VALUES["linebot_db_password"],
        teams_relay_url=SECRET_VALUES["teams_relay_url"],
    )
    base.update(override)
    return SimpleNamespace(**base)


def test_render_emits_expected_keys_only():
    out = config_print.render(_settings_with_secrets())
    expected_keys = {
        "ENV", "CSV_OUTPUT_PATH", "LINE_VERIFY_SIGNATURE",
        "TEAMS_URL_SET", "LINE_SECRET_SET", "LINE_TOKEN_SET",
        "OPENAI_KEY_SET", "LINEBOT_DB_SERVER_SET",
        "LINEBOT_DB_USER_SET", "LINEBOT_DB_PASSWORD_SET",
    }
    keys = {line.split(" ", 1)[0] for line in out.splitlines() if line.strip()}
    assert keys == expected_keys, f"unexpected key set: {keys}"


def test_render_never_prints_secret_values():
    out = config_print.render(_settings_with_secrets())
    for name, value in SECRET_VALUES.items():
        assert value not in out, (
            f"secret value for {name} leaked into config_print output:\n{out}"
        )


def test_secret_set_flags_are_booleans():
    out = config_print.render(_settings_with_secrets())
    # Each *_SET line ends with True or False — never a value or substring.
    set_lines = [
        line for line in out.splitlines() if line.endswith("_SET True")
        or line.endswith("_SET False") or "_SET " in line
    ]
    for line in set_lines:
        if "_SET " not in line:
            continue
        tail = line.rsplit(" ", 1)[1]
        assert tail in ("True", "False"), (
            f"_SET line should end with True/False, got {line!r}"
        )


def test_empty_secrets_render_false_flags():
    s = _settings_with_secrets(
        line_channel_secret="", line_channel_token="",
        openai_api_key="", linebot_db_password="", teams_relay_url="",
    )
    out = config_print.render(s)
    assert "LINE_SECRET_SET False" in out
    assert "LINE_TOKEN_SET False" in out
    assert "OPENAI_KEY_SET False" in out
    assert "LINEBOT_DB_PASSWORD_SET False" in out
    assert "TEAMS_URL_SET False" in out


def test_main_prints_via_render(monkeypatch, capsys):
    monkeypatch.setattr(config_print, "settings", _settings_with_secrets())
    rc = config_print.main()
    captured = capsys.readouterr().out
    assert rc == 0
    # Same redaction guarantee at the CLI surface.
    for value in SECRET_VALUES.values():
        assert value not in captured
    assert "ENV staging" in captured
    assert "CSV_OUTPUT_PATH D:/some/uat/path" in captured
