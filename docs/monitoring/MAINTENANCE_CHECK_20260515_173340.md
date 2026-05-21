# CBAS LineBot production maintenance check — 2026-05-15 17:33

Scope: read-only production maintenance continuation from `SESSION_HANDOFF_20260515_170532.md`.

## Safety boundary observed

No restart, no process kill, no Teams/Power Automate POST, no LINE push, no production DB write, no formal order CSV generation, no `.env` modification, and no secrets printed.

## Handoff reviewed

Source: `docs/monitoring/SESSION_HANDOFF_20260515_170532.md`

Key constraints retained:
- Production root: `D:\Claude_Code\Hermes\LineBot`
- Bot port: `8000`
- Admin port: `8002`
- Read-only monitor entry: `tools/monitoring/linebot_readonly_monitor.py`
- 133008/105070 monitor window: `08:35 ~ 13:30`; outside-window is expected after market window.
- Power Automate resend/replay requires explicit Wayne approval.

Additional note reviewed:
- `docs/monitoring/POWER_AUTOMATE_TEAMS_FIX_20260515.md`
- Power Automate Switch fix: `int(triggerBody()?['monitor_code'])` with numeric cases `133008` / `105070`.
- Adaptive Card newline fix: `replace(triggerBody()?['transfer_text'], decodeUriComponent('%0A'), '\\n')`.

## Read-only production health checks

Command shape:

```bat
cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=src&& D:\miniconda3\envs\cbasenv\python.exe tools\monitoring\linebot_readonly_monitor.py --mode <mode>
```

Results:

### health

- Bot health: OK
- Admin health: OK
- TCP port 8000: OK
- TCP port 8002: OK
- LineBot DB read probe: OK
- Scheduler running: true
- Last scheduler state: outside monitor window, expected at 17:32
- Issues: `[]`

### errors

- Scanned logs: `admin.log`, `admin_stderr.log`, `admin_stdout.log`, `bot.log`, `cf_tunnel.log`
- Issues: `[]`

### logic

- Recent orders audit: OK
- Recent monitor notifications audit: OK
- Teams mapping booleans:
  - relay configured: true
  - 105070 configured: true
  - 133008 configured: true
  - shared Power Automate flow: true
  - payload has monitor_code: true
- Quota recent audit: OK
- Message recent audit: OK
- Issues: `[]`

## Test verification

Targeted regression set:

```bat
D:\miniconda3\envs\cbasenv\python.exe -m pytest tests\test_monitor_133008_email.py tests\test_monitor_105070_no_empty_teams_send.py tests\test_faq_learning_context.py tests\test_learning_ingestion.py tests\test_inventory_security_code_resolution.py -q
```

Result: `25 passed in 1.08s`

Full suite:

```bat
D:\miniconda3\envs\cbasenv\python.exe -m pytest -q
```

Result: `180 passed in 5.48s`

## Git state summary

Branch: `main`

There are uncommitted tracked changes in:
- `src/cbas_linebot/api/templates/dashboard.html`
- `src/cbas_linebot/core/config.py`
- `src/cbas_linebot/features/faq/admin.py`
- `src/cbas_linebot/features/monitors/notifier.py`
- `src/cbas_linebot/features/monitors/repo.py`
- `src/cbas_linebot/features/monitors/scheduler.py`
- `src/cbas_linebot/features/order/handler.py`
- `src/cbas_linebot/features/quota/inventory.py`
- several tests

Untracked items include:
- `docs/monitoring/`
- `tools/`
- monitor dashboard scripts
- new monitor/FAQ/inventory tests
- Power Automate screenshots
- workspace/helper files

No commit/push performed because handoff says not to do that without explicit confirmation.

## Current classification

- Production health: OK by read-only probes.
- Monitoring cron jobs: listed and enabled (`e0833db758d2`, `7a5e099af9d0`, `a0e950a59520`), all last status OK, deliver local.
- Test status: landed changes are test-clean locally (`180 passed`).
- Remaining human approval points:
  1. Whether to replay/補發 historical 133008 Teams notification: requires explicit approval.
  2. Whether to stage/commit/push current formal-environment changes: requires explicit approval.
  3. Whether to remove or archive local screenshot/workspace artifacts before commit: should be reviewed before staging.

## Suggested next safe step

Before committing, prepare a commit-staging checklist that separates:
1. Production code and tests to stage.
2. Documentation to stage.
3. Local screenshots/workspace files to exclude or archive.
4. Any generated/cache files to ignore.

No external side effects should be performed until Wayne approves the specific action.
