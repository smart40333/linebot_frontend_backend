"""Safe runtime config printer — secret-redacted.

Run with `python -m cbas_linebot.core.config_print`. Outputs only the
fields below. Anything credential-shaped is reduced to a boolean
`*_SET` flag — the value itself is never printed.

  ENV
  CSV_OUTPUT_PATH
  LINE_VERIFY_SIGNATURE
  TEAMS_URL_SET
  LINE_SECRET_SET
  LINE_TOKEN_SET
  OPENAI_KEY_SET
  LINEBOT_DB_SERVER_SET
  LINEBOT_DB_USER_SET
  LINEBOT_DB_PASSWORD_SET
"""

from __future__ import annotations

from cbas_linebot.core.config import settings


def render(s) -> str:
    """Pure renderer — accepts anything with the same attribute names as
    `core.config.settings`. Tests pass a SimpleNamespace with sentinel
    secret values to prove they never leak into the output."""
    lines = [
        f"ENV {s.env}",
        f"CSV_OUTPUT_PATH {s.csv_output_path}",
        f"LINE_VERIFY_SIGNATURE {bool(s.line_verify_signature)}",
        f"TEAMS_URL_SET {bool(s.teams_relay_url)}",
        f"LINE_SECRET_SET {bool(s.line_channel_secret)}",
        f"LINE_TOKEN_SET {bool(s.line_channel_token)}",
        f"OPENAI_KEY_SET {bool(s.openai_api_key)}",
        f"LINEBOT_DB_SERVER_SET {bool(s.linebot_db_server)}",
        f"LINEBOT_DB_USER_SET {bool(s.linebot_db_user)}",
        f"LINEBOT_DB_PASSWORD_SET {bool(s.linebot_db_password)}",
    ]
    return "\n".join(lines)


def main() -> int:
    print(render(settings))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
