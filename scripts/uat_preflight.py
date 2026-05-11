"""UAT preflight check — read-only, no DB writes, no CSV writes.

Decides Go / No-Go for an internal UAT session by inspecting `.env`-loaded
settings + the env vars that override host binding for non-local UAT.
Prints results with secret values **redacted**:

  [GO]   …   one bullet per check that passed
  [WARN] …   one bullet per advisory (e.g. TEAMS_RELAY_URL empty)
  [NOGO] …   one bullet per blocking issue

Exit code:
  0 — Go (no NOGO rows; WARN rows allowed)
  1 — No-Go (one or more NOGO rows)

Override env vars (read at the OS level, not from `.env`):
  UAT_ALLOW_NON_LOCAL_BIND=1
      Permits BOT_HOST / ADMIN_HOST values other than 127.0.0.1. Use only
      when UAT is intentionally exposed to the LAN under explicit ops
      sign-off; otherwise leave unset.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PROJECT_SRC) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC))

from cbas_linebot.core.config import settings  # noqa: E402

GO   = "GO"
WARN = "WARN"
NOGO = "NOGO"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_ROOT = (PROJECT_ROOT / "csv").resolve()


@dataclass
class CheckRow:
    level: str          # GO | WARN | NOGO
    label: str
    detail: str         # human-readable; secrets must already be redacted


def _present(value: object) -> str:
    """Boolean-style render: 'set' / 'missing'. Never returns the value."""
    return "set" if value else "missing"


def _csv_path_classification(csv_path_str: str) -> tuple[str, str]:
    """Return (level, detail). Detail does NOT echo secrets."""
    if not csv_path_str:
        return NOGO, "CSV_OUTPUT_PATH is empty"
    try:
        resolved = Path(csv_path_str).resolve()
    except Exception as exc:
        return NOGO, f"CSV_OUTPUT_PATH unresolvable: {exc!s}"
    if resolved == CSV_ROOT:
        return NOGO, (
            f"CSV_OUTPUT_PATH points to the production csv root "
            f"({CSV_ROOT}). UAT must use a sub-folder."
        )
    name_lower = str(resolved).lower()
    if not any(tok in name_lower for tok in ("uat", "staging", "test")):
        return NOGO, (
            f"CSV_OUTPUT_PATH does not contain uat/staging/test: "
            f"{resolved}"
        )
    return GO, f"CSV_OUTPUT_PATH = {resolved}"


def run_checks(s, env: dict | None = None) -> list[CheckRow]:
    """Pure function — returns an ordered list of CheckRows.

    `s` is anything with the same attribute names as `core.config.settings`
    (real settings or a SimpleNamespace from tests).
    `env` defaults to os.environ; tests pass a dict to avoid pollution.
    """
    if env is None:
        env = os.environ
    out: list[CheckRow] = []

    # ── CSV path ────────────────────────────────────────────────────────
    level, detail = _csv_path_classification(s.csv_output_path)
    out.append(CheckRow(level, "csv_output_path", detail))

    # ── LINE signature verification ─────────────────────────────────────
    if bool(s.line_verify_signature):
        out.append(CheckRow(GO, "line_verify_signature", "true"))
    else:
        out.append(CheckRow(
            NOGO, "line_verify_signature",
            "must be true for UAT; only acceptable as false in local dev",
        ))

    # ── Host bind: BOT_HOST / ADMIN_HOST ────────────────────────────────
    # Honour the test-passed `env` mapping; only fall back to os.environ
    # when the caller didn't override it.
    override_active = (
        env.get("UAT_ALLOW_NON_LOCAL_BIND") in ("1", "true", "yes")
    )

    def _host(name: str, value: str) -> CheckRow:
        # Strip whitespace so a stray space in `.env` doesn't false-NOGO.
        v = (value or "").strip()
        if v in ("127.0.0.1", "localhost"):
            return CheckRow(GO, name.lower(), f"{v} (LAN-only)")
        if override_active:
            return CheckRow(WARN, name.lower(), (
                f"{v} but UAT_ALLOW_NON_LOCAL_BIND is set — "
                f"ensure ops has signed off"
            ))
        return CheckRow(NOGO, name.lower(), (
            f"{v} — must be 127.0.0.1 (or set UAT_ALLOW_NON_LOCAL_BIND=1)"
        ))

    out.append(_host("BOT_HOST",   s.bot_host))
    out.append(_host("ADMIN_HOST", s.admin_host))

    # ── Required secrets — present/missing only, NEVER printed ──────────
    required = [
        ("line_channel_secret", s.line_channel_secret),
        ("line_channel_token",  s.line_channel_token),
        ("openai_api_key",      s.openai_api_key),
        ("linebot_db_server",   s.linebot_db_server),
        ("linebot_db_user",     s.linebot_db_user),
        ("linebot_db_password", s.linebot_db_password),
    ]
    for name, value in required:
        if value:
            out.append(CheckRow(GO, name, "set"))
        else:
            out.append(CheckRow(NOGO, name, "missing — set in .env"))

    # ── Teams relay URL — empty is a WARN, not a NOGO ───────────────────
    if s.teams_relay_url:
        out.append(CheckRow(GO, "teams_relay_url", "set"))
    else:
        out.append(CheckRow(WARN, "teams_relay_url", (
            "missing — settlement will exercise the failure path; "
            "valid for UAT but tell testers what to expect"
        )))

    return out


def _format(rows: list[CheckRow]) -> str:
    lines = []
    for r in rows:
        lines.append(f"  [{r.level}] {r.label}: {r.detail}")
    return "\n".join(lines)


def _verdict(rows: list[CheckRow]) -> str:
    if any(r.level == NOGO for r in rows):
        return NOGO
    if any(r.level == WARN for r in rows):
        return WARN
    return GO


def main() -> int:
    print("# CBAS LINE Bot — UAT preflight (read-only)")
    rows = run_checks(settings)
    print(_format(rows))
    verdict = _verdict(rows)
    print(f"\nVerdict: {verdict}")
    if verdict == NOGO:
        print(
            "\nFix the [NOGO] items in `.env` (and/or set "
            "UAT_ALLOW_NON_LOCAL_BIND with sign-off) before starting "
            "the UAT session. Re-run this preflight; it must finish "
            "with verdict GO or WARN."
        )
    elif verdict == WARN:
        print("\nProceed with UAT but document the [WARN] items in the session log.")
    else:
        print("\nAll checks pass — proceed to manual UAT (§4 of the runbook).")
    return 1 if verdict == NOGO else 0


if __name__ == "__main__":
    sys.exit(main())
