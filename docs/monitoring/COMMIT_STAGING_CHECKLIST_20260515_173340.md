# CBAS LineBot commit staging checklist — 2026-05-15 17:33

Purpose: prepare a safe review/staging plan only. No files were staged, committed, pushed, deleted, or moved.

## Verified before this checklist

- Read-only production monitor health/errors/logic: OK, issues `[]`.
- Targeted tests: `25 passed`.
- Full tests: `180 passed`.
- Current branch: `main`.

## Candidate groups to stage after Wayne approval

### A. Production monitor / notification code

Tracked changes:
- `src/cbas_linebot/core/config.py`
- `src/cbas_linebot/features/monitors/notifier.py`
- `src/cbas_linebot/features/monitors/repo.py`
- `src/cbas_linebot/features/monitors/scheduler.py`

New tests/docs/tools likely paired with this group:
- `tests/test_monitor_133008_email.py`
- `tests/test_monitor_105070_no_empty_teams_send.py`
- `tools/monitoring/linebot_readonly_monitor.py`
- `tools/monitoring/linebot_health_check.py`
- `tools/monitoring/linebot_error_scan.py`
- `tools/monitoring/linebot_logic_audit.py`
- `tools/monitoring/linebot_daily_report.py`
- `tools/monitoring/linebot_terminal_dashboard.py`
- `scripts/open_monitor_dashboard.bat`
- `scripts/open_monitor_dashboard.ps1`
- `docs/monitoring/SESSION_HANDOFF_20260515_170532.md`
- `docs/monitoring/POWER_AUTOMATE_TEAMS_FIX_20260515.md`
- `docs/monitoring/MAINTENANCE_CHECK_20260515_173340.md`

Review before staging:
- Whether `_test_133008_teams.py`, `_test_105070_teams.py`, `_debug_133008.py` should be committed, moved under a dev-only folder, or excluded.
- Confirm no webhook URLs/secrets are embedded in any test/helper script.

### B. FAQ Learning v2 / Admin context UI

Tracked changes:
- `src/cbas_linebot/features/faq/admin.py`
- `src/cbas_linebot/api/templates/dashboard.html`

New/modified tests likely paired:
- `tests/test_faq_learning_context.py`
- `tests/test_learning_ingestion.py`

Review before staging:
- Confirm UI text and new decisions (`identity_binding`, `action_only`, `LLMAction`) match Wayne's desired terminology.
- Confirm no production data export files are accidentally included.

### C. Inventory / quota security-code resolution

Tracked changes:
- `src/cbas_linebot/features/quota/inventory.py`

New tests likely paired:
- `tests/test_inventory_security_code_resolution.py`

Review before staging:
- Confirm Chinese CB name resolution uses local `CB_Info` before AS/400 TCRI lookup.
- Confirm ambiguous partial names return candidates rather than silently selecting `TOP 1`.

### D. Order handler / smart-order tests

Tracked changes:
- `src/cbas_linebot/features/order/handler.py`
- `tests/test_e2e_dry_run.py`
- `tests/test_silent_non_order_identity_replies.py`
- `tests/test_smart_order_dialogue.py`
- `tests/test_smart_order_round5.py`
- `tests/test_uat_round2_fixes.py`

Review before staging:
- This is a large diff (`order/handler.py` dominates the tracked changes). Review separately from monitoring before committing.
- Ensure no formal order CSV is created by tests or helper code.
- Reconfirm order-reply backend-only behavior remains intact.

## Likely exclude / do not stage without review

- `tools/monitoring/__pycache__/`
- any `__pycache__/` under tests/tools
- `LineBot.code-workspace` unless Wayne wants editor config committed
- `pam2.png`
- `powerautomate*.png` screenshots unless documentation intentionally references them and they contain no secrets/customer data
- `FAQ/常用回覆(給LLM的).txt` unless it is intentionally part of approved FAQ/LLM knowledge and content is reviewed
- `tools/_install_karpathy_to_hermes.sh` looks unrelated to LineBot production maintenance and should not be staged into this repo unless Wayne explicitly wants it

## Suggested commit split

If Wayne approves committing, prefer separate commits:

1. `feat: add read-only LineBot monitor checks`
2. `fix: restore 133008 email and guard monitor notifications`
3. `feat: add FAQ learning context workflow`
4. `fix: resolve CB security names before AS400 quota lookup`
5. `fix: update smart order dialogue handling` or similar, after separate review of `order/handler.py`

Do not commit/push yet; this checklist is only preparation.
