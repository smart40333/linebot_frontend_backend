# CBAS LineBot — Work Log

Incremental change log. **Most recent entry on top.** Every entry is anchored
to either an audit item or a feature ticket so the next reader can understand
the *why* without reading the diff.

Entry format:

```
### YYYY-MM-DD HH:MM — short title  (Pn.x audit / TICKET-XXX)
- Why:    one sentence; what was wrong / requested
- Files:  comma-separated paths
- Change: bullet points of the actual edits (no fluff)
- Verify: how it was tested (pytest / smoke / manual)
```

Source of P-codes:
[`docs/audits/2026-05-06-cbas-linebot-audit-with-owner-constraints.md`](audits/2026-05-06-cbas-linebot-audit-with-owner-constraints.md)

---

## 2026-05-11 13:06 — Enable Admin Dashboard access from internal LAN

User feedback:
- Another intranet computer could not open `10.72.228.120:8002`.

Files changed:
- `.env`
  - Changed `ADMIN_HOST` from `127.0.0.1` to `0.0.0.0` so uvicorn listens on all local interfaces. Secrets were not printed.
- Windows Firewall
  - Added inbound allow rule `CBAS LineBot Admin 8002` for TCP 8002 on Domain/Private profiles.
- `docs/runbooks/CBAS_LineBot_Startup_Runbook.md`
  - Documented internal LAN Admin URL `http://10.72.228.120:8002/` and troubleshooting checks.

Verification:
- Restarted Admin service.
- `Get-NetTCPConnection -State Listen -LocalPort 8002` shows `LocalAddress=0.0.0.0`.
- Local health passed at `http://127.0.0.1:8002/health`.
- LAN-IP health from the host passed at `http://10.72.228.120:8002/health`.
- Firewall rule `CBAS LineBot Admin 8002` exists and allows TCP 8002 inbound.

## 2026-05-11 12:58 — Startup runbook and fixed cloudflared webhook domain

User feedback:
- Write startup documentation covering both one-click startup and separate service startup.
- Change the cloudflared / LINE webhook domain to `https://bot.psccbas.com/webhook/line-bot`.

Files changed:
- `docs/runbooks/CBAS_LineBot_Startup_Runbook.md`
  - Added startup runbook with one-click start/stop, separate Bot/Admin/cloudflared startup, health checks, preflight command, and fixed LINE webhook URL.
- `scripts/start_all.ps1`
  - One-click startup now starts the tunnel with hostname `bot.psccbas.com` and prints the fixed LINE webhook URL.
- `scripts/start_cloudflared_only.ps1`
  - Added separate cloudflared-only startup wrapper for `https://bot.psccbas.com -> http://localhost:8000`.
- `scripts/start_tunnel.py`
  - Added `--hostname` support with default `bot.psccbas.com`; empty hostname remains available for temporary quick-tunnel testing.
- `src/cbas_linebot/api/bot_app.py`
  - Added explicit trailing-slash webhook route `/webhook/line-bot/` while preserving `/webhook/line-bot`.
- `scripts/stop_all.ps1`
  - Fixed PowerShell parse issue and kept it ASCII-safe for one-click stop.
- `docs/CBAS_LineBot_Formal_UAT_Preflight.md`
  - Linked the startup runbook and fixed webhook URL in the process-health section.

Verification:
- `python3 -m py_compile` passed for `scripts/start_tunnel.py` and `src/cbas_linebot/api/bot_app.py`.
- PowerShell parser check passed for `start_all.ps1`, `start_cloudflared_only.ps1`, `restart_bot_only.ps1`, `restart_admin_only.ps1`, and `stop_all.ps1`.
- Restarted Bot service.
- Health/webhook smoke passed: Bot `status=ok`, `service=cbas-linebot`, `monitor_scheduler.running=true`, and local POST to `/webhook/line-bot/` returned HTTP 200.

## 2026-05-11 12:36 — Formal-test final adjustments: CSV directory, FAQ LLM drafts, bind-success notice

User feedback:
- Order CSV output must go to `\\10.72.228.228\Users\wayne.huang\AppData\Local\CBAS\自動匯入`.
- Admin FAQ learning should let the LLM draft an answer first, then let Admin edit/approve.
- After customer ID binding succeeds, push this notice: `謝謝提供身分驗證，您的帳號已綁定。我們將只認此帳號為您本人，並僅於此視窗發送關於交易或是交割上的訊息`.

Files changed:
- `.env`
  - Set `CSV_OUTPUT_PATH` to the requested network import directory. No secrets changed or printed.
- `src/cbas_linebot/features/identity/notifications.py`
  - Updated bind-success push text to the exact requested message. Existing Admin/manual bind and pending auto-match flows already call the centralized `push_bind_success()`.
- `src/cbas_linebot/features/faq/admin.py`
  - FAQ learning candidates now support `draft=true` and use the configured LLM to generate review-only proposed answers.
  - Added `POST /api/faq/learning-review` to persist Admin edit/approve/reject/defer decisions in `dbo.FAQ_LearningReview`; nothing is auto-promoted to active FAQ.
- `src/cbas_linebot/api/templates/dashboard.html`
  - FAQ Learning tab now has an LLM draft toggle, editable answer textarea, category/notes fields, decision select, and save-review button.
- `docs/CBAS_LineBot_Formal_UAT_Preflight.md`
  - Updated CSV go-live verification path.

Verification:
- Python syntax check passed for FAQ admin, identity notifications, and config.
- Dashboard JavaScript `node --check` passed.
- Restarted Admin and Bot services.
- Health smoke: Admin `ok`, Bot `ok`, monitor scheduler `running=true`.
- FAQ candidate API smoke with `draft=false` returned successfully.
- FAQ learning-review save smoke returned `{ok:true, decision:defer}` using a clearly marked `DEMO-HERMES FAQ smoke - safe to delete` row.
- Settings smoke confirmed `CSV_OUTPUT_PATH` is configured. A non-writing `Test-Path` from this session could not reach the network share, so formal CSV-path verification should be repeated in the production Windows runtime/account before real order UAT.

## 2026-05-08

## 2026-05-08 17:06 — Formal-test scope, monitor scheduler, Orders tab, FAQ template, and docs cleanup

User feedback:
- Teams confirmation writeback to Admin is not needed for first go-live; Teams chat history is sufficient.
- When LineBot is ON, 133008/105070 monitors must also be ON during 08:35-13:30.
- Settlement relay automation should wait until FAQ/intent quality is mature enough to avoid noisy backend reviews.
- First formal-test scope: order CSV, quota inquiry logging/reply, unresolved question capture for FAQ learning, customer binding, and 133008/105070 formal monitoring.

Files changed:
- `src/cbas_linebot/features/monitors/scheduler.py`
  - Added bot-process monitor scheduler with 08:35-13:30 active window and background loop.
  - Runs both 133008 and 105070 checks through existing monitor repository/Power Automate notifier path.
- `src/cbas_linebot/api/bot_app.py`
  - Starts/stops monitor scheduler with the LineBot FastAPI lifespan.
  - `/health` now includes monitor scheduler status.
- `src/cbas_linebot/api/templates/dashboard.html`
  - Orders tab now has recent OrderLog rows and a detail panel instead of a skeleton-only card.
- `src/cbas_linebot/api/admin_app.py`
  - Dashboard module status labels updated: inventory/monitors live, orders partial, FAQ template, settlement deferred.
- `docs/templates/FAQ_Learning_Review_Template.md` and `.csv`
  - Added owner-review templates for post-launch real customer Q&A learning.
- `scripts/uat_preflight.ps1`
  - Added formal UAT preflight script for Bot/Admin health, modules, orders, quota, monitors dry-run, and messages API.
- `docs/CBAS_LineBot_Formal_UAT_Preflight.md`
  - Added first formal-test checklist and go/no-go criteria.
- `docs/plans/CBAS_LineBot_Phase1_Admin_Dashboard_Roadmap.md`
  - Cleaned outdated v1 quota and skeleton wording; documented v2 formula and current go-live scope.

Verification:
- `python3 -m py_compile` passed for monitor scheduler and bot app.
- Restarted Bot with `scripts/restart_bot_only.ps1`; Bot health OK and showed `monitor_scheduler.running=true`.
- Dashboard JS check passed with `node --check`.
- Restarted Admin with `scripts/restart_admin_only.ps1`; Admin health OK.
- `scripts/uat_preflight.ps1` passed all checks, including 133008/105070 dry-run endpoints.

Caveats:
- Teams confirmation writeback to Admin remains intentionally deferred.
- Settlement relay automation remains intentionally deferred until FAQ/intent quality is mature.
- Formal live quota/order tests still need to be run with an actual bound UAT customer in the production environment.

## 2026-05-08 14:45 — Teams monitor notification message wording

User feedback:
- The Teams group chat received the card correctly, but the monitor message body needed business-specific wording.

Files changed:
- `src/cbas_linebot/features/monitors/repo.py`
  - 133008 `transfer_text` now renders as: `CBAS 在途庫存新增通知`, 商品代碼, CLN, ASW, 合計, and generated file name like `YYYYMMDD_CODE_ASW.txt`.
  - 105070 `transfer_text` now renders as the requested 處置股票申請開放通知 wording, including stock list and email/蓋章 follow-up note.

Verification:
- Python syntax check passed for `features/monitors/repo.py`.
- Direct builder smoke confirmed sample 133008 output exactly includes `商品代碼: 55344`, `CLN: 0`, `ASW: 200000`, `合計: 200000`, `檔案: 20260508_55344_ASW.txt`.
- Direct builder smoke confirmed sample 105070 output includes `⚠️ 處置股票申請開放通知` and `申請開放處置股票：33881 崇越電一`.
- Restarted Admin with `scripts/restart_admin_only.ps1`; `/health` returned `service=cbas-linebot-admin` and `status=ok`.

## 2026-05-08 14:35 — Unified 133008/105070 Power Automate payload fields

User feedback:
- The Teams card was received correctly, but the 105070 branch also needs complete right-side settings and a stable shared payload shape.

Files changed:
- `src/cbas_linebot/features/monitors/repo.py`
  - Added common `event_key`, `trade_date`, and `transfer_text` fields to both 133008 and 105070 payload previews.
  - Kept `monitor_code` as the Power Automate branch key so one workflow can split between 133008 and 105070 cards.

Verification:
- Python syntax check passed for monitor repo/admin/notifier modules.
- Restarted Admin with `scripts/restart_admin_only.ps1`; `/health` returned `service=cbas-linebot-admin` and `status=ok`.
- Admin dry-run smoke for both `/api/monitors/105070/check` and `/api/monitors/133008/check` confirmed payload previews now include: `monitor_code`, `title`, `stock_list`, `transfer_text`, `event_key`, `trade_date`, `detected_at`.

## 2026-05-08 14:28 — Power Automate Teams relay configured for monitor notifications

User feedback:
- User provided the Power Automate HTTP trigger URL and asked Hermes to handle the setup instead of manually testing payloads.

Files changed:
- Updated `.env` only; no URL/token is recorded in source, docs, or this work log.
  - Set `TEAMS_RELAY_URL=[REDACTED]`.
  - Set `TEAMS_133008_URL=[REDACTED]`.

Verification:
- Direct HTTP POST to the Power Automate trigger with a 133008 test payload returned HTTP 202 Accepted.
- Restarted Admin with `scripts/restart_admin_only.ps1`; `/health` returned `service=cbas-linebot-admin` and `status=ok`.
- Formal Admin monitor send for 133008 recorded `dbo.MonitorNotification` row `20260508:55344` with `NotifyStatus=success`.

Caveat:
- The current flow can send the Teams adaptive card, but Hermes-side confirmation tracking still needs the planned ack fields/API if we want Dashboard to show who pressed Confirm and when.

## 2026-05-08 13:05 — Admin 133008/105070 Teams monitor endpoints and UI

User feedback:
- Start integrating the `133008 / 105070` monitor tab; notifications should go to Teams via Power Automate.
- Handle what can be handled autonomously, and ask only if an external Power Automate value/action is needed.

Files changed:
- Added `src/cbas_linebot/features/monitors/`:
  - `notifier.py`: Power Automate/Teams JSON POST helper. URLs are read only from `.env`; no secrets are hardcoded or logged.
  - `repo.py`: detection logic for `105070` from legacy `CBAS.dbo.RPT_Monitor`, detection logic for `133008` from `RPT_Monitor` plus AS/400 `FSPFLIB.CBASPROD`, payload preview builders, and per-day notification idempotency table `dbo.MonitorNotification` in `CBAS_LineBot`.
  - `admin.py`: Admin API under `/api/monitors`.
- Updated `src/cbas_linebot/core/config.py`.
  - Added `teams_133008_url` and `teams_105070_url`, with fallback to existing `teams_relay_url`.
- Updated `src/cbas_linebot/api/admin_app.py`.
  - Mounted the monitors router.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Replaced the skeleton monitor tab with 133008/105070 check, Teams dry-run, formal send buttons, payload preview, and notification log display.

Verification:
- Python syntax check passed for config, monitor modules, and Admin app.
- Dashboard JavaScript check passed with `node --check`.
- Direct Windows Python smoke:
  - `MonitorNotification` table creation/status succeeded.
  - `105070` detection returned 0 current rows.
  - `133008` detection returned 1 current new row and built a transfer payload preview.
- Admin restarted with `scripts/restart_admin_only.ps1`; health `ok`.
- Admin API smoke:
  - `/api/monitors/status` reachable.
  - `/api/monitors/105070/check?notify=false&dry_run=true` reachable.
  - `/api/monitors/133008/check?notify=false&dry_run=true` returned 1 detected/new row with preview.

Remaining external requirement:
- `.env` currently has no configured Power Automate/Teams URL for `TEAMS_133008_URL`, `TEAMS_105070_URL`, or `TEAMS_RELAY_URL`. Formal Teams send will report missing configuration until those are provided. Do not paste or document the URL in work logs or chat; store it in `.env` only.

## 2026-05-08 12:35 — Dashboard overview customer readonly details and preference toggles

User feedback:
- Keep the quota page as-is for now.
- On Dashboard overview customer search, show `BNKNAME`, `BNKBRAH/BNKBRH`, `BNKACTNO`, `CENTERNO`, `ADDRESS`, `EMAIL`, and `CELLPHONE`.
- Those customer details must be read-only; only `AuctionNofi`, `IPO_Info`, and `ready_to_pay` may be changed via On/Off switches.
- The three overview blocks (`未綁定`, `待驗證`, `客戶綁定/查詢`) should also use large category color blocks like the quota page.

Files changed:
- Updated `src/cbas_linebot/features/identity/repo.py`.
  - `/api/identity/search` now returns read-only customer detail fields from `dbo.LineID`: `CELLPHONE`, `BNKNAME`, `BNKBRH`, `BNKACTNO`, `CENTERNO`, and `ADDRESS2`.
  - Existing `save_push_prefs()` remains scoped to only `AuctionNofi`, `IPO_Info`, and `ready_to_pay`.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Added read-only customer-detail inputs in the overview customer query card.
  - Added three switch controls for `AuctionNofi`, `IPO_Info`, and `ready_to_pay`.
  - Search result selection populates the read-only fields and switches; switch changes call `/api/identity/push-prefs`.
  - Added large category color blocks for `未綁定 LINE 用戶`, `待驗證 Pending`, and `客戶綁定 / 查詢`.

Verification:
- Python syntax check passed for identity/admin app files.
- Dashboard JavaScript check passed with `node --check`.
- Admin restarted with `scripts/restart_admin_only.ps1`; health `ok`.
- API smoke confirmed customer-search response includes bank/account/address/contact fields and dashboard HTML includes the three switches plus readonly customer fields.
- HTML smoke confirmed the three overview category card classes are served by the restarted Admin app.

## 2026-05-08 12:10 — Admin quota UI rollback backup and category color blocks

User feedback:
- The current UI version is acceptable; create a rollback backup before additional tweaks.
- Move `建議可給張數` next to `目前群組庫存` in the colored summary boxes.
- Make all small quota summary boxes use the same purple color.
- Add category colors to larger sections so operators can find sections faster: lookup, recent customer inquiries, decision card, formula distribution, raw distribution, holdings, summary, manual add.

Rollback backup:
- Created `docs/backups/admin_quota_ui_20260508_121050/`.
- Backup contains:
  - `dashboard.html`
  - `inventory.py`
  - `admin.py`
  - `repo.py`
  - `README.md` with rollback mapping.

Files changed:
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Unified small qboxes to purple.
  - Added a fourth qbox for `建議可給張數`, next to current group inventory.
  - Removed the duplicate `建議可給張數` row from the detail table.
  - Added category-specific card classes and colored card headers/borders for the quota tab.
  - Wrapped formula distribution, raw TCRI distribution, and ASPROD holdings into colored cards.

Verification:
- Python syntax check passed for Admin/quota files.
- Dashboard JavaScript check passed with `node --check`.
- Static dashboard check confirmed category classes, four qbox layout, and suggested quantity moved into qbox.
- Admin restarted with `scripts/restart_admin_only.ps1`; health `ok`.
- API smoke still returns formula `implemented_tcri_cumulative_mix_v2`; sample `W200362017` / `16095` current `858`, limit `584`, suggested `0`.

## 2026-05-08 11:50 — Admin quota UI polish: time precision, colored blocks, row colors

User feedback:
- Show CMoney update time only to minute precision.
- Give different color blocks to different quota-decision sections.
- In the decision card, show `總張數`, then `群組上限`, then `目前群組庫存`; remove the explanatory parentheses after the last two.
- If current group quantity exceeds the group limit, show the quantity in red; otherwise green.
- Remove `TotalStorQty` columns from both `TCRI 分布 / 可給額度公式` and `TCRI 原始分布` because total quantity is already shown above.
- Color `IsOverLimit=True` red and `False` green.

Files changed:
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Added colored quota summary boxes for total, limit, and current group quantity.
  - Added `fmtMinute()` for minute-level time display.
  - Added color-aware table cell rendering for `IsOverLimit`.
  - Removed `TotalStorQty` from formula and raw distribution tables.

Verification:
- Syntax check passed for Admin/quota Python files.
- Dashboard JavaScript check passed with `node --check`.
- Admin restarted with `scripts/restart_admin_only.ps1`; health `ok`.
- API smoke still returns formula `implemented_tcri_cumulative_mix_v2`; sample `W200362017` / `16095` current group qty `858`, limit `584`, over-limit true.
- Static HTML check confirmed qbox UI, minute formatter, no `TotalStorQty` in the two display table column lists, and red/green `IsOverLimit` classes.

## 2026-05-08 11:35 — Quota formula v2: cumulative TCRI 5-9 / 6-9 caps and guarantee-bank exceptions

User feedback:
- Replace the old standalone TCRI 5 cap with a cumulative policy: TCRI 5, 6, 7, 8, 9 combined may not exceed 50% of total current inventory.
- Replace the old standalone TCRI 6 cap with a cumulative policy: TCRI 6, 7, 8, 9 combined may not exceed 15% of total current inventory.
- Normal guaranteed securities are treated as TCRI 1-4 even if their TCRI is worse, e.g. a guaranteed TCRI 8 security is unrestricted.
- If the guarantee bank is 板信銀行 or 陽信銀行, the guaranteed security is treated as TCRI 5 instead of TCRI 1-4.

Files changed:
- Updated `src/cbas_linebot/features/quota/inventory.py`.
  - Added `TCRI5_9_LIMIT_RATIO = 0.50`, `TCRI6_9_LIMIT_RATIO = 0.15`, and special bank rules for `板信` / `陽信`.
  - Added guarantee classification: normal guaranteed -> `unrestricted`; 板信/陽信 guaranteed -> `tcri5`.
  - Changed exclusive raw buckets to `unrestricted`, `tcri5`, `tcri6_9`, `outside_policy`, `unknown`.
  - Added cumulative `PolicyGroups`:
    - `tcri5_9_policy`: TCRI 5 + TCRI 6-9, cap 50%.
    - `tcri6_9_policy`: TCRI 6-9, cap 15%.
  - For a TCRI 5 asked security, suggested quantity uses remaining `tcri5_9_policy`.
  - For a TCRI 6-9 asked security, suggested quantity uses the smaller remaining value between `tcri5_9_policy` and `tcri6_9_policy`.
  - Updated `formula_status` to `implemented_tcri_cumulative_mix_v2`.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Changed the visible formula description to the new cumulative cap rule.
  - Decision card now shows the applicable formula group instead of only the raw TCRI bucket.
  - Formula table now displays cumulative policy groups first, and raw TCRI distribution separately.

Verification:
- Syntax check passed:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/features/quota/inventory.py src/cbas_linebot/features/quota/repo.py src/cbas_linebot/features/quota/admin.py src/cbas_linebot/api/admin_app.py`
- Dashboard JavaScript check passed with `node --check`.
- Pure policy smoke confirmed:
  - TCRI 8 without guarantee -> `tcri6_9`.
  - TCRI 8 with normal guarantee -> `unrestricted`.
  - TCRI 8 with 板信 guarantee -> `tcri5`.
  - Example total 100: TCRI 5-9 group qty 70 / cap 50; TCRI 6-9 group qty 20 / cap 15.
- Live sample smoke after Admin restart:
  - Admin health `ok`.
  - sample `W200362017` + `16095` returned formula `implemented_tcri_cumulative_mix_v2`.
  - total `1169`, TCRI 5-9 group `858` / `73.40%`, cap `584`, suggested `0`.
  - TCRI 6-9 group `390` / `33.36%`, cap `175`.

## 2026-05-07

## 2026-05-07 19:05 — Admin quota decision explanation, percent display, and LINE quota response push

User feedback:
- Clarify where `目前群組庫存` and `群組上限` come from.
- In `TCRI 分布 / 可給額度公式`, add total inventory quantity and display ratio as a percentage.
- In the quota decision card, add an operator input for the actual approved quantity and a send button that pushes a LINE message like `此檔OOO可以給您XX張額度`.

Files changed:
- Updated `src/cbas_linebot/features/quota/inventory.py`.
  - Each quota bucket now includes `TotalStorQty` and `RatioDisplay` such as `40.03%`.
  - `RatioPct` remains numeric for API consumers, while UI uses `RatioDisplay`.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Decision card now shows:
    - `總張數`.
    - `目前群組庫存` with explanatory text: same TCRI bucket current inventory from the distribution.
    - `群組上限` with explanatory text: total inventory times bucket cap ratio.
  - Distribution table now includes `TotalStorQty` and `RatioDisplay`.
  - Added `實際要給客戶的張數` input, message preview, and `送出給客戶` button.
- Updated `src/cbas_linebot/features/quota/repo.py`.
  - Added `mark_quota_replied()` to update existing `dbo.Quota_Asking` rows with `ProvidedQty`, `Replied='Y'`, and `Comment`.
- Updated `src/cbas_linebot/features/quota/admin.py`.
  - Added `POST /api/quota/respond`.
  - Looks up bound LINE ID by CUSID.
  - Pushes `此檔{security_name}（{security_code}）可以給您{provided_qty}張額度。` through LINE Messaging API.
  - Writes an assistant `MessageLog` audit row after successful push.
  - Updates `Quota_Asking` reply fields when a selected inquiry ID is present.
  - Supports `dry_run=true` for safe smoke testing without sending LINE.

Business clarification:
- `目前群組庫存` is not the asked single security's inventory. It is the customer's current total holdings in the same quota bucket as the asked security.
  - Example target `16095` is TCRI 5, so `目前群組庫存` = customer's current TCRI 5 bucket inventory.
- `群組上限` is calculated from total current ASPROD open inventory:
  - TCRI 5: `floor(total_stor_qty * 0.25)`.
  - TCRI 6: `floor(total_stor_qty * 0.15)`.

Verification:
- Syntax check passed:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/features/quota/inventory.py src/cbas_linebot/features/quota/repo.py src/cbas_linebot/features/quota/admin.py`
- Dashboard JavaScript check passed with `node --check`.
- Admin restarted with `scripts/restart_admin_only.ps1`; exit 0.
- HTTP smoke after restart returned health `ok`.
- Dry-run response smoke confirmed no LINE push and produced:
  - total_stor_qty `1169`.
  - TCRI5 ratio `40.03%`.
  - current bucket qty `468`.
  - limit qty `292`.
  - message `此檔大亞五（16095）可以給您3張額度。`.

## 2026-05-07 18:45 — Admin quota tab layout fix and click-to-load reliability

User feedback:
- The `查詢庫存/額度` button appeared not to produce visible results.
- The quota tab should be rearranged:
  - left side first block: customer inventory / quota query,
  - left side second block: manual quota add,
  - right side: customer dialogue / recent inquiry content,
  - bottom full-width: security inquiry summary.

Files changed:
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Rebuilt the `客戶庫存 / 額度` tab into a left/right layout:
    - `.quota-left`: inventory query/result card, then manual quota add card.
    - `.quota-right`: recent customer inquiry dialogue list.
    - `.full-width`: 14-day security summary at the bottom.
  - Moved inventory result output directly inside the left inventory card so the user sees query results immediately below the button.
  - Replaced inline `onclick='pickQuotaAsk(JSON.stringify(row))'` row payloads with an indexed `quotaRecentRows` array and `pickQuotaAskByIndex(i)` to avoid fragile inline JSON/escaping issues.
  - Added explicit `查詢中…` loading state and visible error output in `loadInventory()`; API failures now render in the result area instead of appearing like a dead button.
  - Kept click-to-prefill behavior: clicking a recent inquiry fills CUSID/security/manual add fields and runs `loadInventory()`.

Verification:
- Dashboard JavaScript check passed:
  - extracted `<script>` and ran `node --check`.
- Admin restarted with `scripts/restart_admin_only.ps1`; exit 0.
- HTTP/API smoke after restart returned:
  - health `ok`, service `cbas-linebot-admin`.
  - `/api/quota/recent?days=14` returned 93 rows.
  - `/api/customer/inventory?cusid=W200362017&security_code=16095` returned `source_status=connected`, security `16095`, status `over_limit`, suggested `0`.
- Admin HTML served from port 8002 contains the new `quota-layout` and no longer contains the old combined `近兩週額度詢問總結` block.

## 2026-05-07 18:25 — Phase-1 Admin quota inquiry queue, two-week summary, and CMoney guarantee source

User request:
- Use CMoney for whether a CB is guaranteed / secured.
- In Admin quota tab, show customer quota inquiries directly.
- Clicking an inquiry should pre-fill CUSID/security and immediately show the customer's ASPROD inventory plus the suggested quota.
- The quota tab should also summarize the last two weeks of customer inquiries: which security was asked, how many times, and how many 張.
- Create fake/demo data for UI inspection; create tables in `CBAS_Linebot` if needed.

Files changed / added:
- Updated `src/cbas_linebot/features/quota/inventory.py`.
  - Merges guarantee context from MSSQL `dbo.CB_Info.[債券擔保情形]` by security code.
  - Adds `GuaranteeStatus` and `CMoneyUpdateDate` to holdings and `quota_decision`.
  - Available-quota formula now treats CMoney `債券擔保情形` as the authoritative guarantee source when present; keyword fallback remains only if CMoney has no usable value.
- Updated `src/cbas_linebot/features/quota/repo.py`.
  - `quota_recent()` now returns `ID`, `Comment`, `ProvidedQty`, `Replied` in addition to date/customer/security/chat fields.
  - `quota_summary()` summarizes recent inquiries by security with `AskCount`, `TotalQty`, `LastAskedDate`, and `CustomerCount`.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - The `客戶庫存 / 額度` tab now has:
    - near-two-week inquiry summary table,
    - recent inquiry list showing customer message content,
    - clickable inquiry rows/buttons that pre-fill `CUSID` and target security, then call the live inventory/quota API,
    - quota decision card that displays CMoney guarantee status and last CMoney update time.
- Added `scripts/seed_demo_quota_asks.py`.
  - Seeds 8 `DEMO-HERMES:%` rows into existing `dbo.Quota_Asking` for UI demonstration.
  - Demo summary after seed:
    - `16095 大亞五`: 3 asks / 35 張.
    - `24552 全新二`: 2 asks / 14 張.
    - `11011 台泥一乙`: 1 ask / 20 張.
    - `23291 華泰一`: 1 ask / 6 張.
    - `15142 亞力二`: 1 ask / 5 張.

Database:
- Reused existing `dbo.Quota_Asking`; no new table was necessary for this UI step.
- Demo rows are identifiable by `Chat LIKE 'DEMO-HERMES:%'`.

Verification:
- Syntax check passed:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/features/quota/inventory.py src/cbas_linebot/features/quota/repo.py src/cbas_linebot/features/quota/admin.py src/cbas_linebot/api/admin_app.py scripts/seed_demo_quota_asks.py`
- Dashboard JavaScript check passed:
  - extracted `<script>` and ran `node --check`.
- Demo seed script passed in Windows `cbasenv`:
  - output `seeded 8 DEMO-HERMES quota asks`.
- Direct smoke passed:
  - `quota_summary(14)` returned 40 summary rows.
  - `quota_recent(14)` returned 92 recent rows.
  - first demo recent row: CUSID `W200362017`, security `16095`, name `大亞五`, quantity `12`, chat `DEMO-HERMES: 客戶問大亞五還有沒有額度，想要12張`.
  - inventory/quota for `W200362017&security_code=16095` returned:
    - `source_status=connected`
    - `formula_status=implemented_tcri_mix_v1`
    - CMoney `GuaranteeStatus=無`
    - `TcriCode=0005`, `CreditRating=BBB`
    - status `over_limit`, suggested `0`, current TCRI5 qty `468`, limit `292`, total `1169`.
- Admin restarted with `scripts/restart_admin_only.ps1`; exit 0.
- HTTP smoke after restart returned:
  - health `ok`, service `cbas-linebot-admin`
  - `/api/quota/summary?days=14` returned 40 rows.
  - `/api/quota/recent?days=14` returned 92 rows.
  - `/api/customer/inventory?cusid=W200362017&security_code=16095` returned formula `implemented_tcri_mix_v1`, status `over_limit`, suggested `0`.

Caveat / next work:
- The dashboard uses existing `Quota_Asking` rows; LINE-side automatic quota inquiry capture is still next work.
- PowerShell JSON output showed Chinese mojibake in terminal, but Windows Python UTF-8 direct smoke output confirmed DB values are correct.
- Next step: wire LINE quota inquiry intent/resolver so real customer messages create `Quota_Asking` rows and Admin opens with the same prefill behavior.

## 2026-05-07 17:55 — Phase-1 Admin TCRI mix available-quota formula

User rule confirmed:
- Available quota depends on two things:
  1. The TCRI bucket of the security the customer is asking about.
  2. The customer's current inventory distribution by TCRI bucket.
- Buckets:
  - TCRI 1-4 or guaranteed securities: unrestricted.
  - TCRI 5: customer may hold at most 25% of total current `STORQTY`.
  - TCRI 6: customer may hold at most 15% of total current `STORQTY`.
- Example: if total current inventory is 100 張, TCRI 5 cap is 25 張 and TCRI 6 cap is 15 張. If current TCRI 5 inventory is 30 張, suggested TCRI 5 quota is 0; if current TCRI 5 inventory is 20 張, suggested quota is 5 張.

Files changed:
- Updated `src/cbas_linebot/features/quota/inventory.py`.
  - Added TCRI bucket classification:
    - `unrestricted`: TCRI 1-4 or guaranteed.
    - `tcri5`: TCRI 5, cap = floor(total current `STORQTY` * 25%).
    - `tcri6`: TCRI 6, cap = floor(total current `STORQTY` * 15%).
    - `outside_policy`: known TCRI outside current formula, manual review.
    - `unknown`: no usable TCRI/guarantee signal.
  - Added `quota_distribution` output with total inventory, bucket quantity, ratio, cap quantity, remaining quantity, and over-limit flag.
  - Added optional target lookup for `security_code` from `ASTCRI`/`ASBDEM`.
  - Added `quota_decision` output when `security_code` is supplied:
    - unrestricted target -> `SuggestedQtyDisplay = 不限制`.
    - TCRI 5/6 target -> suggested quantity = max(0, cap qty - current bucket qty).
    - target not found / outside policy -> manual review / 0 suggestion.
- Updated `src/cbas_linebot/api/admin_app.py`.
  - `GET /api/customer/inventory` now accepts optional `security_code` query parameter.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Inventory tab text now shows the TCRI mix rule.
  - `詢問標的代號` is passed to the API as `security_code`.
  - Result area now displays:
    - target available-quota decision,
    - TCRI bucket distribution,
    - ASPROD grouped holdings,
    - per-security quota bucket context.

Verification:
- Syntax check passed:
  - `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/api/admin_app.py src/cbas_linebot/features/quota/inventory.py`
- Dashboard JavaScript check passed:
  - extracted `<script>` and ran `node --check`.
- Direct AS/400 repository smoke using sample customer `W200362017` and target `16095` returned:
  - `source_status=connected`
  - `formula_status=implemented_tcri_mix_v1`
  - `total_stor_qty=1169`
  - target `16095` is TCRI 5.
  - TCRI 5 current qty = 468, limit = 292, suggested = 0.
  - TCRI 6 current qty = 330, limit = 175.
- Admin restarted with `scripts/restart_admin_only.ps1`; exit 0.
- Admin health/API smoke returned:
  - `health=ok`, `service=cbas-linebot-admin`
  - inventory API source `connected`
  - formula `implemented_tcri_mix_v1`
  - target status `over_limit`, suggested `0`.

Caveat / next work:
- Guaranteed-security detection currently uses available text fields such as `CreditRating`, `TcriCode`, and `SecurityName` for guarantee keywords. The AS400 table reference did not expose a clear dedicated guarantee flag. If a confirmed AS400/CB_Info field exists for 有擔保/無擔保, wire that exact field next and replace the keyword fallback.
- LINE-side quota inquiry routing is not implemented yet; this is Admin/API formula support only.

## 2026-05-07 17:20 — Phase-1 Admin customer inventory + quota context from ASPROD

User request:
- Import the local Claude skills under `C:\Users\wayne.huang\.claude\skills` into Hermes skills.
- Start the customer inventory + quota inquiry work.
- Customer inventory should query AS/400 `ASPROD`, select rows where `STORQTY <> 0`, group by security code, and include TCRI rating/classification.
- Table reference files are under `D:\Claude_Code\AS400_Tables`.

Skill import:
- Copied all local Claude skill folders into `~/.hermes/skills/`:
  - `as400-connection`
  - `cmoney-adox`
  - `finlab`
  - `markitdown`
  - `mssql-connection`
  - `trading-indicators`
- Loaded `as400-connection` before implementing the AS/400 query.

AS/400 table mapping confirmed:
- `D:\Claude_Code\AS400_Tables\AS400資料表欄位-ASPROD(ASO契約主檔new).TXT`
  - `ASPROD` library/schema: `FSPFLIB`
  - relevant fields:
    - `PRDID`: contract id
    - `CUSID`: customer id
    - `CBCODE`: CB/security code
    - `CBTQTY`: original quantity
    - `STORQTY`: remaining inventory quantity
    - `CBTPDT`, `CBTPPRI`, `PERRATE`, `STORPREM`: useful contract/quota context fields
- `ASBDEM`
  - `BDE010`: CB/security code
  - `BDE015`: CB/security name
  - `BDE020`: underlying stock code
- `ASTCRI` discovered from AS/400 metadata search:
  - `BDE010`: CB/security code
  - `TCRICD`: TCRI/rating institution code
  - `CREDITR`: credit rating text
  - `RISK`: risk ratio
  - `LIMIVAL`: limit value in 萬 units

Files changed / added:
- Added `src/cbas_linebot/features/quota/inventory.py`.
  - New AS/400 repository for customer inventory lookup.
  - Query rule: `FSPFLIB.ASPROD WHERE STORQTY <> 0 AND CUSID = ?`.
  - Groups by `CBCODE`.
  - Joins `ASBDEM` for name and `ASTCRI` for TCRI/rating context.
  - Returns JSON-ready fields:
    - `SecurityCode`, `SecurityName`, `StorQty`, `ContractCount`
    - `FirstEffDate`, `LastSetDate`, `PutDate`, `PutPrice`, `ExerciseRatePct`, `StorPremTotal`
    - `TcriCode`, `CreditRating`, `RiskRatio`, `LimitValueWan`
- Updated `src/cbas_linebot/api/admin_app.py`.
  - `GET /api/customer/inventory?cusid=...` now calls the live AS/400 inventory repository instead of returning a not-connected placeholder.
  - Dashboard modules marks `客戶庫存 / 額度` as `partial`.
- Updated `src/cbas_linebot/api/templates/dashboard.html`.
  - Customer Inventory tab now states source as AS/400 `FSPFLIB.ASPROD`.
  - Results table now displays ASPROD grouped holdings and TCRI/rating context.
  - Optional frontend filter by security code/name is supported.
- Updated `scripts/restart_admin_only.ps1`.
  - Removed redirected stdout/stderr startup pattern that caused the restart tool call to wait until timeout.
  - Script now exits cleanly after confirming port 8002 listener.
- Updated `docs/plans/CBAS_LineBot_Phase1_Admin_Dashboard_Roadmap.md`.
  - Inventory is no longer pure placeholder; it is partially wired to AS/400 ASPROD.
  - Remaining decision is final “可給額度” formula.

Verification:
- `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/features/quota/inventory.py src/cbas_linebot/api/admin_app.py src/cbas_linebot/features/quota/admin.py` passed.
- Extracted dashboard JavaScript and ran `node --check`; passed.
- Direct AS/400 repository smoke using sample non-zero customer `W200362017` returned:
  - `source_status=connected`
  - `holding_count=91`
  - `total_stor_qty=1169`
  - first sample rows include TCRI fields such as `CreditRating`, `TcriCode`, `RiskRatio`, `LimitValueWan`.
- Admin service restarted with `scripts/restart_admin_only.ps1`; script now exits successfully.
- Health check returned `{"status":"ok","service":"cbas-linebot-admin","ws_clients":1,"unbound_size":0}`.
- API smoke:
  - `GET /api/customer/inventory?cusid=W200362017`
  - returned `{"cusid":"W200362017","source_status":"connected","holding_count":91,"total_stor_qty":1169}`.
  - first 3 holding rows returned security code, remaining quantity, credit rating, TCRI code, risk ratio, and limit value.

Important caveats / next work:
- The final “可給額度” number is not calculated yet. Current dashboard exposes the needed context (`STORQTY`, `LIMIVAL`, `RISK`, `CreditRating`) but marks formula status as `formula_pending`.
- Need Ethan to confirm the exact available-quota formula and whether `LIMIVAL` should be treated as per-security cap, remaining cap, or only reference limit.
- Security names from AS/400 may need encoding/name-source validation in the UI; if garbled, prefer joining to the existing CMoney-sourced `CB_Info`/security resolver for display names while keeping ASPROD as the inventory source.
- Next likely step: wire quota inquiry flow so when a customer asks for quota, Admin can open the customer inventory tab pre-filled by CUSID/security and create/update `Quota_Asking` with one click.

## 2026-05-07 16:45 — Phase-1 Admin dashboard tab skeleton and roadmap

User request:
- Pause order and FAQ fixes for now; move to large project buckets and begin Phase 1.
- Build the Admin backend/dashboard skeleton first.
- Dashboard must be split by tabs for different functions.
- Besides existing first-page quota + binding/customer overview, add:
  - FAQ learning area: daily review of today’s conversations, possible Q&A candidates, owner review/edit workflow as future learning document.
  - Customer inventory/holdings area: when a customer asks, operator can look up customer holdings and available quota context in one place.
  - Existing monitor status plus future 133008/105070 Teams integration.
- Record all recommendations, completed work, and planned work in detail.

Files changed / added:
- Added roadmap: `docs/plans/CBAS_LineBot_Phase1_Admin_Dashboard_Roadmap.md`.
- Rebuilt dashboard template: `src/cbas_linebot/api/templates/dashboard.html`.
- Added FAQ learning API skeleton: `src/cbas_linebot/features/faq/admin.py`.
- Added dashboard/customer inventory skeleton endpoints: `src/cbas_linebot/api/admin_app.py`.
- Added admin-only restart helper: `scripts/restart_admin_only.ps1`.

Roadmap recorded:
- A. 身分綁定與客戶識別
- B. 下單流程
- C. FAQ / Knowledge Base
- D. 額度詢問
- E. Settlement / 交割 / 履約 / 轉達 Teams
- F. 133008 / 105070 狀態監控與 Teams 通知
- G. Admin 後台
- H. 資料同步 / Master Data / DB schema
- I. 營運部署 / UAT / 監控 / Log / Health Check

Dashboard skeleton landed:
- Tab 1: `Dashboard 總覽`
  - Keeps existing concepts: unbound LINE users, pending identity, customer search/bind/unbind, today quota, live activity.
- Tab 2: `FAQ 學習`
  - Calls `GET /api/faq/learning-candidates`.
  - Pulls today’s question-like user messages from `MessageLog` as learning-only candidates.
  - Shows editable answer textarea and review status UI placeholders.
  - Does not automatically promote raw chat into active FAQ.
- Tab 3: `客戶庫存 / 額度`
  - Adds customer inventory + quota context search UI.
  - Adds `GET /api/customer/inventory?cusid=...` contract.
  - Currently returns explicit `source_status=not_connected` until owner confirms inventory/available-quota data source and fields.
  - Keeps manual quota inquiry add UI.
- Tab 4: `下單`
  - Skeleton order-monitoring tab using recent Task rows for now.
  - Future: OrderLog, CSV status, failed CSV, pending confirmation, retry/idempotency filters.
- Tab 5: `Teams / Settlement`
  - Lists settlement relay rows from `/api/relays`.
  - Keeps rule: customer-facing “已轉達” only after Teams success.
- Tab 6: `133008 / 105070`
  - Placeholder monitor cards referencing `ON_THE_WAY_133008/` and `ON_THE_WAY_105070/`.
  - Future: central worker status, dedupe, Teams/Power Automate result, cutoff, last error.
- Tab 7: `System / Logs`
  - Shows module contract, recent LLM runs, recent MessageLog rows, health refresh.

New API endpoints:
- `GET /api/faq/learning-candidates?day=YYYY-MM-DD&limit=N`
  - Review skeleton derived from daily `MessageLog` user questions.
  - Returns `Question`, `SeenCount`, `LastSeenAt`, sample CUSID/name/task, blank `ProposedAnswer`, and `ReviewStatus=needs_review`.
- `GET /api/faq?limit=N`
  - Lists active FAQ rows for future dashboard use.
- `GET /api/customer/inventory?cusid=...`
  - Stable placeholder contract for future holdings + quota context integration.
- `GET /api/dashboard/modules`
  - Lists current dashboard tabs and live/skeleton/partial status.

Verification:
- `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/api/admin_app.py src/cbas_linebot/features/faq/admin.py` passed.
- Extracted dashboard JS and ran `node --check`; passed.
- Admin dashboard root returned HTTP 200.
- `GET /api/dashboard/modules` returned tab metadata.
- `GET /api/customer/inventory?cusid=A123456789` returned explicit not-connected skeleton contract.
- `GET /api/faq/learning-candidates?limit=5` returned today’s candidate rows from `MessageLog`.
- Admin service restarted on port 8002; health returned `{"status":"ok","service":"cbas-linebot-admin","ws_clients":1,"unbound_size":0}`.

Important caveats / next work:
- Inventory and “可給額度” are not wired yet; need owner to specify source table/query/fields before returning real data.
- FAQ learning currently produces review candidates only; no persistence/approve/edit/reject DB workflow yet.
- 133008/105070 scripts currently remain reference folders; production integration should move secrets/webhooks to `.env`/settings, add notification logs, dedupe, worker health, and Admin controls.
- Orders tab is a broad skeleton; should be wired to OrderLog/CSV status next.
- Admin restart helper was added for port 8002; current Admin is already healthy.

## 2026-05-07 16:18 — UAT Round-4 order dialogue: compact CB code + @price during candidate selection

User-reported UAT issue:
- After `賣2467`, bot correctly found multiple CB candidates (`志聖二 (24672)`, `志聖三 (24673)`), but when the user replied `24672 @350`, it treated the whole reply as an unrecognized candidate-selection response.
- Expected behavior: understand `24672 @350` as selecting `24672`, preserving sell side from the pending order and price `350`, then ask only for missing quantity.

Changes landed:
- Updated `src/cbas_linebot/features/order/handler.py`:
  - Added compact confirmation-reply parser for `code@price`, `code @price`, `code 3張 @price`, and similar forms.
  - In `continue_confirmation`, exact code lookup now uses the parsed code even when the message also contains price/quantity tokens.
  - If candidate is selected but quantity is still missing, flow re-enters order handling with the selected CB and parsed price, producing a contextual prompt like: `請問您要賣出「志聖二 (24672)」幾張？例如：20張`.
  - Avoids falling into generic fuzzy search for `24672 @350`, which previously caused `沒有讀懂您的回覆`.

Verification:
- `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/features/order/handler.py` passed.
- Targeted monkeypatch smoke verified `continue_confirmation(text="24672 @350", pending sell candidates)` produces: `請問您要賣出「志聖二 (24672)」幾張？例如：20張`, and saves pending slot state with `security_code=24672`, `bs=S`, `price=350.0`, `missing_fields=["張數"]`.
- Bot service restarted via `scripts/restart_bot_only.ps1`; health check returned `{ "status": "ok", "service": "cbas-linebot" }`.

## 2026-05-07 15:32 — UAT Round-4 fixes: binding status, re-bind guard, FAQ routing

User-reported UAT issues:
- 「綁定過了嗎？」was not understood by the generic classifier.
- Already-bound users could submit another identity verification payload; they must not be allowed to re-bind, and Admin should be notified.
- Unbound users with an existing pending identity row should be asked whether to replace old pending data before overwriting it.
- FAQ questions were not getting answers reliably.

Changes landed:
- Added deterministic identity gates in `src/cbas_linebot/agent/orchestrator.py` before generic classification:
  - binding-status question detection and DB-state answer;
  - pending identity replacement yes/no continuation;
  - name+email identity intake before generic classifier.
- Added identity helpers in `src/cbas_linebot/features/identity/intake.py`:
  - `looks_like_binding_status_query`;
  - `handle_binding_status_query`;
  - `continue_pending_change_confirmation`;
  - already-bound guard inside `_verify_and_bind_or_queue`, blocking all new identity verification attempts from a bound LINE account and notifying Admin with `BIND-DUP`.
- Added customer messages in `src/cbas_linebot/features/identity/notifications.py`:
  - current binding status;
  - pending identity replacement confirmation.
- Added `pending_get` in `src/cbas_linebot/features/identity/repo.py`.
- Improved FAQ path:
  - deterministic FAQ fallback in orchestrator for question-shaped CBAS/system/help messages classified as `unclear`;
  - active-FAQ-only keyword fallback in `src/cbas_linebot/features/faq/repo.py` and `handler.py`, still not using raw History/chat as production truth.

Verification:
- `PYTHONDONTWRITEBYTECODE=1 python3 -m py_compile src/cbas_linebot/agent/orchestrator.py src/cbas_linebot/features/identity/intake.py src/cbas_linebot/features/identity/notifications.py src/cbas_linebot/features/identity/repo.py src/cbas_linebot/features/faq/handler.py src/cbas_linebot/features/faq/repo.py` passed.
- Full pytest still not rerun in this WSL environment due known ODBC runtime limitation.

## 2026-05-07 15:09 — Import reviewed FAQ + Word + PowerPoint into active FAQ DB
- Why: owner finished a first pass of the FAQ review file and decided raw chat mining is too inefficient without context; use this curated review version plus the authored Word/PPT material as the first active FAQ baseline, then supplement later.
- Files:
  - `scripts/import_curated_faq_sources.py` (new)
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.md`
  - `learning_material/FAQ/統一證券CBAS開戶與交易攻略.docx`
  - `learning_material/FAQ/cbas_qa.pptx`
  - `docs/reviews/db_backups/faq_active_backup_before_curated_import_20260507_150851.json` (generated DB backup)
- Change:
  - Parsed owner-reviewed MD using the import rule: `yes` uses `Word所述`, `edit` uses `我edit過後的回答`, `reject` skips.
  - Parsed approved Word manual into section-level FAQ entries.
  - Parsed PowerPoint into slide-level FAQ entries.
  - Generated embeddings for all imported questions.
  - Marked the previous active FAQ rows from the same curated sources inactive before insert to avoid duplicates, then inserted the new baseline as active FAQ.
- Import counts:
  - Review MD: 200 total; 2 yes, 26 edit, 172 reject → 28 imported.
  - Word manual: 10 imported.
  - PowerPoint: 14 imported.
  - Total inserted after dedupe: 52.
- Verify:
  - Before import: active/searchable FAQ = 18/18.
  - After import: active/searchable FAQ = 52/52.
  - Active source counts verified in DB: `history_qa_candidates_docx_answered_for_review.md` 28, `統一證券CBAS開戶與交易攻略.docx` 10, `cbas_qa.pptx` 14; all have embeddings.

### 14:19 — FAQ review file: add Word/chat/owner-edit columns
- Why: owner asked the review MD to show the customer question, Word manual answer, original chat answer, and a separate owner-edited answer field; if `edit` is selected, future import must use the owner-edited answer as the source of truth.
- Files:
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.md`
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.csv`
  - `scripts/rewrite_history_qa_with_docx.py`
- Change:
  - Rewrote all 200 HQA entries to fields: `客戶問題`, `Word所述`, `原chat回答`, `我edit過後的回答`.
  - Added top-level import rule: yes → Word answer, edit → owner-edited answer, reject → skip.
  - Seeded `我edit過後的回答` with the current Word answer when `edit` was already checked; otherwise left a fill-in placeholder.
  - Updated the regeneration script so future outputs keep the same review/import schema.
- Verify:
  - Count check: 200 HQA entries and 200 occurrences of each required field.
  - CSV counterpart regenerated with `word_answer`, `original_chat_answer`, `owner_edited_answer`, and `import_rule` columns.
  - `python3 -m py_compile scripts/rewrite_history_qa_with_docx.py` passed.
- Backup:
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.md.bak_before_owner_edit_field`
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.csv.bak_before_owner_edit_field`

### 13:38 — Round-7 single-candidate wording + DOCX-grounded FAQ review file
- Why: owner clarified two behavior rules: for a single fuzzy CB match like `我要賣宇瞻`, do not stop at `請問是宇瞻一嗎`; directly say one CB was found and ask the missing qty/price. Also, while a prior target confirmation is pending, a new order-shaped message like `我要賣辛耘` must switch to that new target instead of replying `沒有讀懂`. For FAQ review, owner asked the assistant to use the approved Word manual first, so owner reviews corrected answers rather than raw mined admin replies.
- Evidence:
  - Recent `MessageLog` Task 52: `我要賣宇瞻` → bot asked only target confirmation for `宇瞻一`; later `我要賣辛耘` remained trapped in the old pending confirmation and replied `沒有讀懂您的回覆`.
  - Source manual extracted from `learning_material/FAQ/統一證券CBAS開戶與交易攻略.docx`.
- Files:
  - `src/cbas_linebot/features/order/handler.py`
  - `tests/test_smart_order_round5.py`
  - `tests/test_smart_order_dialogue.py`
  - `scripts/rewrite_history_qa_with_docx.py` (new)
  - `docs/reviews/cbas_docx_knowledge_extract.txt` (new generated extract)
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.md` (new generated owner review file)
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.csv` (new generated owner review file)
- Change:
  - Single fuzzy CB + missing slots now resolves the single CB into state and prompts in one step, e.g. `已為您找到 1 檔對應的可轉債：宇瞻一 (82711)。請問您要賣出「宇瞻一 (82711)」幾張、價格多少？例如：20張@110`.
  - Single fuzzy CB + quantity only now says it found `宇瞻一 (82711)` and asks only price.
  - Pending target confirmation now recognizes order-shaped replacement messages. `我要賣辛耘` is normalized to query `辛耘`, side `S`; multiple candidates then ask the customer to choose `辛耘一/辛耘二` instead of saying `沒有讀懂`.
  - DOCX rewrite script preserves the owner-edited approval MD entries, extracts the approved Word manual, masks PII, and generates 200 review rows with `A_docx_grounded` plus the original masked admin answer in a details block. No DB writes.
- Review artifacts:
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.md`
  - `docs/reviews/history_qa_candidates_docx_answered_for_review.csv`
  - `docs/reviews/cbas_docx_knowledge_extract.txt`
- Verify:
  - TDD RED observed first: new Round-7 tests failed for single-candidate direct missing-slot prompt and pending replacement `我要賣辛耘`.
  - Targeted order regression: `test_smart_order_round5.py`, `test_smart_order_dialogue.py`, `test_uat_round3_followups.py` → 12 passed.
  - Full suite: `pytest -q` → 148 passed.
  - `py_compile` clean; `scripts/env_check.py` OK; `scripts/uat_preflight.py` WARN only due to missing `TEAMS_RELAY_URL`.
  - Bot service restarted on `127.0.0.1:8000`; health `HTTP_STATUS:200`, listener PID 29376, session `proc_fc776380ac76`.
- Guardrails:
  - The new FAQ review outputs are file-only. No `KnowledgeDraft` or active FAQ DB writes were executed.
  - Secrets/connection strings/webhooks were not printed; source refs remain hashed.

### 13:09 — Round-6 order target confirmation + History Q&A approval list
- Why: live LINE UAT showed two dialogue gaps: `不要` during final order confirmation was not recognized as cancellation, and fuzzy CB names like `買宇瞻` / `買辛耘` were treated as if the raw name were a confirmed CB target before the bot first guided the customer to the actual listed CB (`宇瞻一`, multiple `辛耘*` candidates). Owner also asked for a concrete review list mined from customer chats + admin answers.
- Evidence:
  - Recent `MessageLog`: `我要買宇瞻` → bot asked `買進「宇瞻」幾張、價格多少`; after `10張@120`, it asked final confirmation for `宇瞻一`; customer replied `不要`, but bot said it did not understand instead of cancelling.
  - Recent `MessageLog`: `買辛耘` → bot asked qty/price before showing that there are multiple actual CB candidates (`辛耘一`, `辛耘二`).
- Files:
  - `src/cbas_linebot/features/order/handler.py`
  - `tests/test_smart_order_round5.py`
  - `scripts/export_history_qa_candidates.py` (new)
  - `docs/reviews/history_qa_candidates_for_approval.md` (new generated review list)
  - `docs/reviews/history_qa_candidates_for_approval.csv` (new generated review list)
- Change:
  - Added `不要` / `不用` / `先不要` to confirmation negative tokens; these now cancel the pending order and do not generate CSV.
  - Added target-confirm prompts for fuzzy-name orders with missing qty/price: single candidate asks `請問您是要買進「宇瞻一 (82711)」嗎？`; multiple candidates ask the customer to pick the actual listed CB before qty/price.
  - The selected/confirmed CB target remains in `pending_confirmation`; after customer confirms the target, the normal missing-field flow asks only for the remaining qty/price, then final confirmation still gates CSV generation.
  - Added a read-only History Q&A export script. It mines `learning_material/chats/*.csv`, pairs customer-question-like messages with following non-user/admin answers, redacts email/phone/ID/long numbers/URLs, and exports an approval list without writing DB.
- Review artifacts:
  - `docs/reviews/history_qa_candidates_for_approval.md`: 200 candidate Q&A items with approve/edit/reject checkboxes.
  - `docs/reviews/history_qa_candidates_for_approval.csv`: same candidates in spreadsheet form.
  - Mining summary: 11,991 raw candidates scanned; 200 exported for first owner review batch; no `KnowledgeDraft` or active FAQ DB writes.
- Verify:
  - TDD RED observed first: new tests failed for `不要` and `買宇瞻` target confirmation before implementation.
  - `tests/test_smart_order_round5.py` → 5 passed.
  - Targeted order regression: `test_smart_order_round5.py`, `test_smart_order_dialogue.py`, `test_uat_round3_followups.py` → 11 passed.
  - Full suite: `pytest -q` → 147 passed.
  - `py_compile` clean; `scripts/env_check.py` OK; `scripts/uat_preflight.py` WARN only due to missing `TEAMS_RELAY_URL`.
  - Bot service restarted on `127.0.0.1:8000`; health `HTTP_STATUS:200`, listener PID 2240, session `proc_cc45b58b13a3`.
- Guardrails:
  - No History candidate was promoted to active FAQ.
  - No live DB `KnowledgeDraft` write was executed; owner approval list is file-only pending review.
  - Source filenames in review exports are replaced with stable `source_ref` hashes to avoid exposing customer/admin identifiers in the approval sheet.

## 2026-05-06

### 21:15 — Round-5 log-driven order dialogue fix: ask missing qty/price + final confirmation
- Why: live LINE log showed `賣出 50097` was answered with a generic field list (`張數、價格`) instead of a trading-assistant style question, and after the customer replied `20張@110` the exact-code path generated CSV immediately without the expected final confirmation.
- Evidence:
  - Recent `MessageLog`: user `賣出 50097` → bot generic missing-field list; user `20張@110` → system generated CSV for `榮剛七 S 20@110` with no LINE confirmation prompt.
  - Recent `LLMRun`: classifier correctly extracted `security_code=50097`, `bs=S`, `quantity=0`, `price=0`; root cause was order handler wording/final-confirm flow, not classifier.
- Files:
  - `src/cbas_linebot/features/order/handler.py`
  - `tests/test_smart_order_round5.py` (new)
  - `tests/test_e2e_dry_run.py` (updated expectations: exact-code complete orders now ask confirmation before CSV)
- Change:
  - `_smart_missing_message()` now handles exact-code/name + side with missing `張數、價格`: e.g. `請問您要賣出「榮剛七 (50097)」幾張、價格多少？例如：20張@110`.
  - Exact-code complete orders now create a one-candidate `pending_confirmation` state and ask `請問您是要 ... 嗎？` before any CSV is written.
  - `continue_confirmation(... 是 ...)` calls the normal order write path with `confirmed=True`, so the final confirmation produces CSV without looping back into another confirmation prompt.
- Verify:
  - New RED tests failed before fix, then `tests/test_smart_order_round5.py` → 3 passed.
  - Targeted order suite: `test_smart_order_round5.py`, `test_smart_order_dialogue.py`, `test_uat_round1_fixes.py`, `test_uat_round2_fixes.py`, `test_uat_round3_followups.py` → 57 passed.
  - Full suite: `pytest -q` → 145 passed.
  - `py_compile` clean; `env_check.py` OK; `uat_preflight.py` WARN only due to missing `TEAMS_RELAY_URL`.
  - Bot service restarted on `127.0.0.1:8000`; health `HTTP_STATUS:200`, listener PID 33836.
- FAQ status from same inspection:
  - The DOCX/History learning code was implemented in Round-4, but live DB counts confirm no commit was executed yet: `FAQ=18 active`, `KnowledgeDraft=0`.
  - This is intentional until owner approves commit policy: DOCX can be committed to active FAQ; History-derived Q&A should go to pending KnowledgeDraft review, not directly to active FAQ.

### 20:55 — Round-4 smart dialogue + learning-material ingestion support
- Why: owner asked to run two tracks in parallel: (1) add the new `learning_material` DOCX plus mine History conversations into FAQ learning, and (2) fix the live-dialogue issue where short orders like `宇瞻10張` should behave like a trading assistant, not a field validator.
- Files:
  - `src/cbas_linebot/features/learning/ingest_faq.py`
  - `src/cbas_linebot/features/learning/miner.py`
  - `src/cbas_linebot/features/faq/repo.py`
  - `src/cbas_linebot/features/order/handler.py`
  - `src/cbas_linebot/agent/orchestrator.py`
  - `src/cbas_linebot/intents/classifier.py`
  - `tests/test_learning_ingestion.py` (new)
  - `tests/test_smart_order_dialogue.py` (new)
  - `tests/test_uat_round2_fixes.py` (expectation aligned with nonnumeric-code normalizer)
- Change:
  - Added DOCX parsing via `python-docx`. DOCX ingestion defaults to dry-run; only approved-source authored FAQ/knowledge DOCX can be committed to active FAQ with explicit `--commit`.
  - Added History Q&A miner. It identifies customer-question-like messages followed by account/assistant answers, assigns risk levels, and writes only pending `KnowledgeDraft` rows when explicitly run with `--commit`. It never directly promotes raw History into active customer-facing FAQ.
  - Added `KnowledgeDraft` insert repo helper for pending review candidates.
  - Added deterministic order-slot normalizer: `security_code` is numeric-only; nonnumeric values like `宇瞻` are moved to `security_name`.
  - Bare name + quantity such as `宇瞻10張` / `宇瞻 10張` is promoted to order intent; if no explicit sell token exists, side defaults to buy (`B`).
  - Missing-price wording is now context-aware: `請問「宇瞻」10 張的委託價格是多少？例如：176`. Fuzzy CB confirmation is deferred until price is present.
  - Classifier prompt now explicitly states that `宇瞻10張` is an order draft with default buy side and missing price.
- Verify:
  - TDD RED observed first for both new tracks (`test_learning_ingestion.py` missing parser/miner; `test_smart_order_dialogue.py` failed before normalizer/dialogue fix).
  - Targeted integration: `tests/test_smart_order_dialogue.py tests/test_learning_ingestion.py tests/test_uat_round2_fixes.py::test_bug6_partial_order_preserves_cb_hint tests/test_uat_round2_fixes.py::test_bug6_continuation_resolves_via_fuzzy tests/test_uat_round3_followups.py` → 11 passed.
  - Full suite: `pytest -q` → 142 passed.
  - `py_compile` clean for `src/`, `tests/`, and `scripts/`.
  - `scripts/env_check.py` OK; `scripts/uat_preflight.py` WARN only because `TEAMS_RELAY_URL` is intentionally empty.
  - DOCX dry-run parsed `統一證券CBAS開戶與交易攻略.docx`: 1 DOCX entry, 1 approved-source entry, 0 DB writes.
  - History CSV dry-run mined 11,991 pending candidates from `learning_material\\chats`: low 4,798 / medium 6,131 / high 1,062, 0 DB writes. Raw chat contents were not printed.
  - Bot service restarted on `127.0.0.1:8000`; health returns `{"status":"ok","service":"cbas-linebot"}`.
- Not done / guardrails:
  - No live FAQ/KnowledgeDraft DB writes were executed. Use `--commit` only after owner accepts the review-first behavior and duplicate-control policy.
  - History-derived material remains pending-review learning material, not active FAQ; active customer answers still require approved FAQ/knowledge.

### 19:45 — UAT round-3 follow-up: stale confirmation escape + classifier slot guidance
- Why: live UAT showed the largest remaining quality issue is not network hardening but LLM/dialogue mismatch: stale `pending_confirmation` could swallow unrelated messages like `hi`, and the classifier needed stronger guidance to keep Chinese CB names out of `security_code`.
- Files:
  - `src/cbas_linebot/agent/orchestrator.py`
  - `src/cbas_linebot/features/order/handler.py`
  - `src/cbas_linebot/intents/classifier.py`
  - `tests/test_uat_round3_followups.py` (new)
  - `docs/runbooks/2026-05-06-cbas-linebot-uat-round3-retest-checklist.md` (new)
- Change:
  - Added conservative `should_escape_pending_confirmation(text)` gate: `是` / `否` / numeric picks / order-shaped slot corrections stay in confirmation; greetings and explicit topic changes (quota / settlement / identity / help) escape.
  - Orchestrator now cancels the stale confirmation task, clears its state, opens a fresh task, reattaches the current user message, then classifies and dispatches the current message normally.
  - Classifier system prompt now explicitly says numeric CB codes go to `security_code`, while Chinese/fuzzy CB names like `宇瞻` / `群聯三` go to `security_name`.
  - Added Round-3 retest checklist covering the 7 UAT fixes plus the new escape hatch.
- Verify: TDD RED observed first (`test_pending_confirmation_greeting_escapes_to_classifier` and classifier prompt test failed); after fix `tests/test_uat_round3_followups.py` passes. Full verification: `py_compile` clean, `pytest -q` = 136 passed, `env_check.py` OK, `uat_preflight.py` WARN only because `TEAMS_RELAY_URL` is intentionally empty for failure-path UAT.

### 19:00 — UAT findings report (docs-only)
- Why: tester asked for a single document that captures every issue
  surfaced during live UAT, the root cause for each, and the fix —
  written in the order things actually happened so anyone reading
  later can follow the narrative without diffing commits.
- Files: `docs/reports/2026-05-06-cbas-linebot-uat-findings.md` (new)
- Change: 9-section report:
  1. environment
  2. preflight + service start
  3. round 1 (11 messages, no bugs found, but 'dashboard 假象' explained)
  4. binding via SQL INSERT (incl. the IPO_Info NOT NULL hiccup)
  5. round 2 — bugs 1/2/3 with actual user input → bot reply timeline,
     LLMRun-extracted slot values, root cause in code, and the fix
  6. round 3 — bugs 4/5/6/7, same format
  7. fix statistics (7 logic + 1 wording, 48 tests, 85 → 133 pytest)
  8. open follow-ups
  9. invariants NOT broken
- Verify: doc-only diff. No code or test changes; pytest still 133.

### 18:45 — UAT round-2 bugs: 4 more targeted fixes
- Why: tester's second round surfaced UX issues that the synthetic UAT
  scenarios hadn't covered:
  4. "hi" / "午安" / "有人嗎" / "聯絡我們" → unclear handler dumped the
     long CLARIFY menu instead of a friendly "您好，請問有需要什麼協助嗎？"
  5. Tester typed wrong name (測試二) then corrected to 測試一 → the
     wrong row stayed orphan in `Pending_Identify`; auto-match never
     touched it because that row had no `dbo.LineID` row to match.
  6. `宇瞻買進10張` → bot replied "請補：證券代號、價格" — losing the CB
     hint entirely. After replying `158`, bot still asked for 證券代號.
     Frustrating loop.
  7. Fuzzy-confirmation prompts opened with 「找不到完全相符的可轉債代號」,
     reading like a hard error even though the next line was actually
     proposing a successful match.
- Files (logic):
  - `src/cbas_linebot/features/unclear/handler.py` — added
    `looks_like_greeting()` + `GREETING_REPLY`, branch in `handle()`.
  - `src/cbas_linebot/features/identity/intake.py` — `already_self`
    branch now calls `pending_delete(line_id)`; queue branch deletes
    prior Pending rows before inserting (at-most-one per LineID).
  - `src/cbas_linebot/features/order/handler.py` — guard the
    `intent.security_code = code` overwrite behind `if code:`; reword
    `_ask_confirm_single` and `_ask_choose` to "已為您找到 N 檔
    對應的可轉債".
- Files (tests): `tests/test_uat_round2_fixes.py` (new — 36 tests).
- Change details:
  - **Bug 4.** `looks_like_greeting()` strips whitespace + common
    punctuation, then matches against a small token set
    (`hi/hello/您好/午安/有人嗎/聯絡我們/謝謝/test/測試/…`). Long
    real questions like "我想下單買宇瞻可轉債 10張 145元 急著要 謝謝您"
    explicitly excluded by the `len(norm) <= 8` cap on substring
    matches. Greeting → push `GREETING_REPLY = "您好，請問有需要什麼
    協助嗎？"`.
  - **Bug 5.** Two-line change in `_verify_and_bind_or_queue`. (a) On
    `already_self` short-circuit, `await repo.pending_delete(line_id)`
    cleans any stale typo rows. (b) On the queue branch (no unique
    unbound match), `pending_delete` runs before `pending_insert` so
    one LineID never has more than one Pending row.
  - **Bug 6.** When the exact CB lookup fails, we no longer call
    `intent.security_code = code` (which would set it to ''). Keeping
    the raw user hint means `_missing_fields()` doesn't list 證券代號,
    the saved StateJson preserves the hint, and `continue_slot_fill`
    re-enters `handle()` with the hint intact — the fuzzy gate then
    fires once price + qty + bs are all present and finds the CB.
  - **Bug 7.** Single-candidate prompt now starts "已為您找到 1 檔
    對應的可轉債：…"; multi-candidate prompt starts "已為您找到 N 檔
    可能對應的可轉債". `_ask_no_match` (genuine no-CB-found path)
    unchanged — it still says 找不到 because that's accurate there.
- Verify:
  - `pytest -q` → **133 passed** (was 97; +36 round-2 tests).
  - `tests/test_uat_round2_fixes.py` → all 36 green.
  - One stale `Pending_Identify` row (測試二 / test1@abc.com) for the
    UAT LineID was hand-deleted to clean the dashboard before round 3.
  - Bot+admin restart needed to load patched code.

### 18:00 — UAT round-1 bugs: 3 targeted fixes (no refactor)
- Why: live UAT surfaced three issues that automated tests had missed
  because the test inputs were too clean. Reported by tester 1 after
  a real LINE round:
  1. `10張@145` reply during slot fill → bot kept asking for 價格
  2. CB confirmation locked the conversation: `5張` to correct qty →
     bot replied "沒讀懂"; even retyping the full sentence didn't help
  3. Already-bound customer re-sending name+email → row queued into
     `Pending_Identify`, dashboard showed stale "待驗證" entries
- Files (logic):
  - `src/cbas_linebot/features/order/handler.py` —
    `_parse_isolated_slots` price-fallback guard rewritten; new
    slot-update branch in `continue_confirmation`.
  - `src/cbas_linebot/features/identity/intake.py` — new short-circuit
    when `(CUSNAME, Email)` row's `LineID` equals the current LineID.
  - `src/cbas_linebot/features/identity/notifications.py` — added
    `push_already_bound` + `_greeting_already_bound`.
- Files (tests): `tests/test_uat_round1_fixes.py` (new — 12 tests).
- Change details:
  - **Bug 1.** Old guard refused integer fallback whenever
    `quantity in missing` — that broke `10張@145` because qty was
    consumed via 張-marker but still listed as missing on entry. New
    rule: refuse only when the integer is genuinely ambiguous, i.e.
    qty was missing AND the original text had no 張-marker AND qty
    wasn't just extracted in this same parse. Counter-tests preserve
    the original "8張 → not price=8" behaviour.
  - **Bug 2.** `continue_confirmation` now has step 6 between the
    fuzzy-by-name fallback and the generic "沒讀懂" branch: it runs
    `_parse_isolated_slots(raw, missing=[bs, qty, price])` and, when
    any of (bs, qty, price) actually changes vs the pending state,
    re-asks the SAME candidate(s) with the new values via
    `_save_pending_confirmation`. Customer can correct slots
    in-flight without restarting.
  - **Bug 3.** `_verify_and_bind_or_queue` checks
    `[c for c in candidates if c.get("LineID") == line_id]` BEFORE
    counting unbound rows. Match → `push_already_bound` +
    `notify_feed("BIND-DUP", …)` + `fire("/internal/notify/unbound")`
    so the dashboard drops the stale entry + Task closes `done`. No
    new Pending row is inserted.
- Verify:
  - `pytest -q` → **97 passed** (was 85; +12 new bug-fix tests).
  - Bot process restart required to load the patched code (the
    running PID 35228 still has the old code in memory).
- Followup (NOT done in this round, flagged):
  - Admin Pending list could optionally hide rows whose
    `(CUSNAME, Email)` already corresponds to a bound `LineID`. Not
    strictly necessary since the new logic prevents NEW orphans, but
    cleans up the existing 2 orphans that the user reported. SQL
    cleanup is straightforward; running it is the operator's call.

### 17:30 — Runbook pytest count refresh (docs-only)
- Why: 17:15 added 6 tests (5 `config_print` + 1 host-whitespace) → suite
  is at 85, runbook still cited 79. Phrasing also reworded to avoid
  re-editing every time the count changes.
- Files: `docs/runbooks/2026-05-06-cbas-linebot-internal-uat-runbook.md`
  (§3 step 2 + §7 Go/No-Go bullet)
- Change: both pytest references now read "0 failures; latest known at
  this revision: 85 passed". The latest-known number is informational;
  the contract is **0 failures**.
- Verify: doc-only diff. No source / test edits. pytest, env_check, and
  the preflight script unchanged from 17:15.

### 17:15 — UAT doc/preflight cleanup (review fixes)
- Why: review of the 16:30 round caught (a) the runbook §2 cmd.exe sample
  invoked a non-existent module `cbas_linebot.core.config_print`,
  (b) §3 said "all four must pass" but step 5 is optional, (c) pytest
  count refs were stale (57 → 79), (d) `uat_preflight._host` would NOGO
  on a host value with stray whitespace. Doc/preflight only — no
  business-logic change.
- Files:
  - `src/cbas_linebot/core/config_print.py` (new — runnable module)
  - `tests/test_config_print.py` (new — 5 tests, secret-redaction proof)
  - `scripts/uat_preflight.py` (host strip + dead helper removed)
  - `tests/test_uat_preflight.py` (whitespace test added)
  - `docs/runbooks/2026-05-06-cbas-linebot-internal-uat-runbook.md`
    (§3 wording, pytest count refs)
- Change:
  - **`config_print`** prints exactly the keys requested: `ENV`,
    `CSV_OUTPUT_PATH`, `LINE_VERIFY_SIGNATURE`, plus `*_SET` boolean
    flags for `TEAMS_URL`, `LINE_SECRET`, `LINE_TOKEN`, `OPENAI_KEY`,
    `LINEBOT_DB_SERVER`, `LINEBOT_DB_USER`, `LINEBOT_DB_PASSWORD`. The
    pure `render(s)` function is unit-tested with sentinel secret values
    (`SECRET_LINE_CHANNEL_DO_NOT_LEAK` etc.) — none appear in output.
  - **`uat_preflight._host`** strips whitespace before the `127.0.0.1` /
    `localhost` comparison; new test `test_host_with_whitespace_accepted`
    pins the behaviour. Dead helper `_host_classification` removed.
  - **Runbook §3** rewritten: "Steps 1–4 must pass; step 5 is
    optional/manual." pytest count refs updated to "79+ passed (latest
    known: 79)".
- Verify:
  - `pytest -q` → **85 passed** (was 79; +5 config_print, +1 host
    whitespace).
  - `python -m cbas_linebot.core.config_print` → 10 lines, only
    booleans/flags for credentials. No secret value present in output.
  - `scripts/uat_preflight.py` against current default `.env` →
    `Verdict: NOGO` (csv path is `csv/` root, hosts are `0.0.0.0`)
    unchanged from 16:30.
  - `scripts/env_check.py` → 6/6 OK.

### 16:30 — UAT preflight script + runbook command-block cleanup
- Why: 15:30 runbook had a §2 verification block that mixed bash-style
  `PYTHONPATH=src` with cmd-style `^` continuation — not copy/paste-safe
  on Windows. Owner also asked for an automated read-only preflight that
  flags UAT-blocking config (csv root, signature off, public bind,
  missing secrets) without printing any secret values.
- Files:
  - `docs/runbooks/2026-05-06-cbas-linebot-internal-uat-runbook.md` (§2 + §3 + §7 edits)
  - `scripts/uat_preflight.py` (new — read-only)
  - `tests/test_uat_preflight.py` (new — 22 tests)
- Change:
  - **Runbook §2** verification block replaced with two copy/paste-safe
    options: a single `cmd.exe /c "…"` line and a PowerShell here-string
    using `$env:PYTHONPATH` + `&` invocation. Both print only boolean
    `*_SET` flags for credentials, never the values.
  - **`scripts/uat_preflight.py`** — read-only check with three levels
    (GO / WARN / NOGO). NOGO if: CSV path is the production `csv/` root,
    CSV path doesn't include `uat`/`staging`/`test`, `LINE_VERIFY_SIGNATURE`
    is false, `BOT_HOST` / `ADMIN_HOST` is non-local without
    `UAT_ALLOW_NON_LOCAL_BIND=1`, or any of {LINE secret, LINE token,
    OpenAI key, DB server/user/password} is empty. WARN if `TEAMS_RELAY_URL`
    is empty (valid for UAT — exercises the settlement failure path) or
    if non-local bind is used with the override env var. Secret values are
    NEVER echoed; the report shows `set` / `missing` only.
    Exit 0 on GO/WARN, 1 on NOGO.
  - **Runbook §3** lists the preflight as the 4th verification command.
    The DB-race verifier is now the 5th and remains optional.
  - **Runbook §7** Go/No-Go checklist starts with a "preflight verdict
    GO or WARN" item — anything else is a hard blocker.
  - **`tests/test_uat_preflight.py`** — 22 tests covering: CSV root →
    NOGO, csv/uat → GO, no-marker path → NOGO, empty path → NOGO,
    `line_verify_signature=False` → NOGO, non-local host → NOGO without
    override / WARN with override, `localhost` accepted, every required
    secret missing → NOGO (parametrised), `teams_relay_url` empty → WARN
    only, secret values never appear in any printed row, verdict
    aggregation (any NOGO wins), `main()` exit-code matches verdict.
- Verify:
  - `pytest -q` → **79 passed** (was 57; +22 preflight tests).
  - `scripts/env_check.py` → 6/6 OK; CB_Info still fresh.
  - `scripts/uat_preflight.py` against current default `.env`:
    `Verdict: NOGO` (csv path is `csv/` root, hosts are `0.0.0.0`).
  - With env-var overrides `CSV_OUTPUT_PATH=…\csv\uat`, `BOT_HOST=127.0.0.1`,
    `ADMIN_HOST=127.0.0.1`: `Verdict: WARN` (only because
    `TEAMS_RELAY_URL` is empty, which is acceptable for UAT). Exit code 0.

### 15:30 — Internal UAT runbook + staging checklist (docs only)
- Why: 14:30 closed the integration-test loop; testers / 中台 同仁 now
  need a single document covering scope, env preflight, manual test
  matrix, data-governance markers, rollback, and Go/No-Go before any
  small-scale internal trial. Owner explicitly: "ready for internal UAT,
  NOT production."
- Files: `docs/runbooks/2026-05-06-cbas-linebot-internal-uat-runbook.md` (new)
- Change:
  - Documentation-only. No `src/` or `tests/` edits.
  - Sections: UAT scope, env checklist (no secret values), pre-UAT verify
    commands, A–H test matrix, data-governance markers (`U_UAT_*`,
    `E_UAT`, `UAT_TEST` / `DRY_RUN_TEST`), rollback / stop procedure
    (uvicorn stop, LINE webhook pause, CSV-stop check, error log triage),
    Go/No-Go checklist citing the existing automated coverage, explicit
    list of items NOT certified (production readiness, soak, real
    customers).
  - Reuses existing automated tests (`tests/test_audit_fixes.py`,
    `tests/test_e2e_dry_run.py`, `tests/test_webhook_smoke.py`,
    `scripts/verify_db_dedupe_race.py`) as the evidence base — no new
    tests required.
- Verify: doc-only diff. Pytest / env_check unchanged from 14:30.

### 14:30 — DB integration + webhook HTTP smoke + wording cleanup
- Why: 13:30 mock E2E covered the orchestrator/handler logic but did not
  exercise (1) the real MSSQL filtered unique indices, (2) the FastAPI
  webhook routing, or (3) the env_check freshness branches. Owner also
  flagged the inconsistent 「已轉達／已轉給」 wording.
- Files:
  - `scripts/verify_db_dedupe_race.py` (new — runnable manual)
  - `tests/test_webhook_smoke.py` (new — 8 tests)
  - `tests/test_env_check_cb_info.py` (new — 4 tests)
  - `src/cbas_linebot/features/settlement/handler.py` (REPLY_RELAYED → 已轉達)
  - `tests/test_e2e_dry_run.py` (assertions + docstring updated to 已轉達)
  - `docs/reports/2026-05-06-cbas-linebot-e2e-dry-run-report.md` (wording note)
  - `docs/reports/2026-05-06-cbas-linebot-db-integration-report.md` (new)
- Change:
  - **DB-backed dedupe race verifier** — uses live `CBAS_LineBot` DB but
    only writes test-marker rows (`U_DRY_DB_RACE_*`, `CUSID='E_DRYRUN'`,
    `Content='DRY_RUN_DB_DEDUPE_TEST'`). Test A: two threads claim the
    same `LineMessageID` → 1 winner, 1 loser, 1 row in `MessageLog`.
    Test B: `OrderLog` filtered unique index allows exactly one
    `Status='generated'` per `LineMessageID`, while still permitting a
    sibling `Status='write_failed'`.
  - **FastAPI webhook smoke** — 8 tests via `fastapi.TestClient`:
    valid signature, invalid signature (200 but no orchestrator),
    non-message / non-text events skipped, duplicate event dedupes at
    orchestrator layer, signature-disabled dev path, signature-helper
    fail-closed when secret missing.
  - **CB_Info freshness mock tests** — patch `pyodbc` inside
    `scripts/env_check.py` and exercise empty / stale / fresh / connect-error
    branches. Empty and connect-error fail closed; stale WARNs without
    blocking; fresh OKs.
  - **Wording standardisation** — settlement success now uses
    「您的詢問已轉達結算同仁…」. Failure tests reject both 「已轉達」 and
    「已轉給」 to catch any regression.
  - **CB_Info runtime block** — design note in the new report; NOT
    implemented (env_check stays the launch gate).
- Verify:
  - `pytest -q` → **57 passed** (was 45; +8 webhook smoke, +4 CB_Info mock).
  - `scripts/env_check.py` → 6/6 OK; CB_Info 376 rows, age ≈ 1 d 19 h.
  - `scripts/verify_db_dedupe_race.py` → A PASS, B PASS.
  - Report:
    [`docs/reports/2026-05-06-cbas-linebot-db-integration-report.md`](reports/2026-05-06-cbas-linebot-db-integration-report.md).

### 13:30 — E2E dry-run / mock LINE validation  (audit follow-up: "在接近真實 LINE webhook 的流程下證明 P0/P1 都成立")
- Why: pytest so far covered isolated units; owner asked for an end-to-end
  validation that the whole orchestrator → handler → repo path obeys the
  P0/P1 invariants under simulated traffic — duplicate retries, Teams
  failure, FAQ approved-only, fuzzy CB confirm, slot-fill — without
  hitting prod CSV / DB / LINE / Teams.
- Files: `tests/test_e2e_dry_run.py` (new),
  `docs/reports/2026-05-06-cbas-linebot-e2e-dry-run-report.md` (new)
- Change:
  - 14 new E2E pytest scenarios, each monkey-patches the boundary
    collaborators (line_client, teams_client, every repo) into a shared
    `FakeStore` so we assert on the EXACT side-effect counts.
  - Scenarios cover (A) duplicate webhook, (B) order all-in-one + replay
    idempotency, (C) two-turn slot-fill, (D) fuzzy confirm + 是 + new
    name, (E) FAQ approved-only with `search_history` raising if called,
    (F) Teams success vs failure messaging, (G) CB_Info freshness +
    structural check that order handler consults `find_by_code` before
    CSV.
  - CSV output redirected to per-test `tmp_path/csv/dry_run/` via
    `monkeypatch.setattr(settings, "csv_output_path", …)` so production
    `csv/` is never touched.
  - Test markers: `cusid="E_DRYRUN"`, `cusname="DRY_RUN_TEST"`, line IDs
    `U_DRY_*`, message IDs `m_*` — easy to grep if anything escapes.
- Verify:
  - `pytest -q` → **45 passed** (14 new + 31 prior).
  - `scripts/env_check.py` → 6/6 OK (CB_Info 376 rows, age ≈ 1 d 19 h, fresh).
  - Report at
    [`docs/reports/2026-05-06-cbas-linebot-e2e-dry-run-report.md`](reports/2026-05-06-cbas-linebot-e2e-dry-run-report.md).

### 12:00 — Dedupe ownership: claim is now the FIRST action
- Why: owner spotted that the 11:00 round still ran `_resolve_customer`
  and `_get_or_create_active_task` BEFORE the claim. A duplicate LINE
  webhook would therefore still fire `admin_client.notify_unbound`
  (visible in the dashboard) and could create / touch a Task even though
  no handler ran. "Duplicates must produce zero observable side effects."
- Files: `agent/orchestrator.py`, `storage/repos/message_log.py`,
  `tests/test_audit_fixes.py`
- Change:
  - `handle_user_message` reordered to run `claim_user_message` first
    (with NULL cusid / cusname / task_id). Duplicate ⇒ `return`
    immediately — `_resolve_customer`, `_get_or_create_active_task`,
    `classify`, `dispatch` never execute.
  - New `message_log.attach_context(message_id, cusid, cusname,
    task_id)` backfills the claim row after resolution. Falls back to a
    normal `insert` when `line_message_id` is None (internal dispatch /
    tests).
- Verify: pytest 31/31. New tests:
  - `test_duplicate_webhook_short_circuits_before_side_effects` — fakes
    every collaborator and asserts `_resolve_customer` /
    `_get_or_create_active_task` / `classify` / `dispatch` /
    `task_repo.update` are called exactly once total across two
    webhook deliveries with the same `line_message_id`.
  - `test_no_line_message_id_skips_claim_and_uses_insert` — pins the
    fallback path used by internal callers / tests.

### 11:00 — Audit P0/P1 follow-up (owner: "還沒完成")
Owner reviewed the prior 02:30 sweep and flagged six remaining gaps; this
sub-section closes each one and adds the regression tests that pin the new
invariants. No new features were added.

#### Fix #1 — CSV write must be truly atomic against concurrent racers
- Why: prior round used `tempfile.mkstemp + os.replace`; `os.replace`
  silently overwrites the target so two writers landing on the same path
  could lose one customer's order. Need a kernel-level "create-only"
  primitive.
- Files: `features/order/handler.py`, `tests/test_audit_fixes.py`
- Change:
  - `_atomic_write_csv` now opens via `os.open(O_CREAT|O_EXCL|O_WRONLY)` —
    a single syscall the kernel resolves atomically; `FileExistsError` if
    the target already exists.
  - Added `_atomic_write_with_collision_retry` that loops on
    `FileExistsError`, advancing the suffix `{cusid}_{tail}` →
    `_{n}.csv`. Each attempt is itself O_EXCL so the loop is safe.
  - Removed `tempfile` import + the old `_resolve_unique_path` (TOCTOU).
- Verify: 32-thread same-target race → exactly 1 winner; 16-thread
  collision-retry race → 16 distinct files. Plus
  `test_atomic_write_no_tempfile_leftovers` to pin no `.csvtmp_*`
  detritus.

#### Fix #2 — Webhook idempotency at the DB layer (no SELECT-then-INSERT)
- Why: `exists_by_line_message_id → insert` is racy under LINE's webhook
  retry policy; two simultaneous deliveries could both pass the SELECT
  and both INSERT, yielding two CSVs / two Quota rows / two Settlement
  Teams sends.
- Files: `db/migrations/005_messagelog_dedupe.sql` (NEW),
  `storage/repos/message_log.py`, `agent/orchestrator.py`
- Change:
  - Migration 005 adds a filtered unique index
    `UX_MessageLog_LineMessageID_User` on
    `MessageLog(LineMessageID) WHERE LineMessageID IS NOT NULL AND
    Role = 'user'`. Applied to live DB.
  - New `claim_user_message(...) -> (msg_id, is_duplicate)` performs
    the INSERT inside a try/except; `pyodbc.IntegrityError` ⇒
    duplicate. The DB write IS the dedupe gate.
  - Orchestrator's first DB action is now `claim_user_message`. On
    duplicate it logs and returns immediately — no handler ever runs,
    so no second CSV / Pending row / Quota insert / Teams send.
- Verify: existing tests still green; concurrent-webhook test deferred
  to integration (requires live DB).

#### Fix #3 — Order slot filling persists partial state across turns
- Why: previously a customer typing "買 36913 8張" with no price was
  dropped — they had to re-type the full order. Owner wants merge.
- Files: `features/order/handler.py`, `agent/orchestrator.py`,
  `tests/test_audit_fixes.py`
- Change:
  - When `_missing_fields(intent)` is non-empty, persist
    `Task.StateJson = {order: {security_code, security_name, bs,
    quantity, price, missing_fields, pending_slot_fill: True,
    source_line_message_id}}`. Status stays `waiting_user`.
  - New `_parse_isolated_slots(text, missing)` regex helper handles
    short replies like `"122.65"`, `"8張"`, `"買"`, `"36913"`. The
    `missing` list disambiguates ambiguous integers; a stripped `張`
    marker prevents the qty digit from being mis-read as a price.
  - New `continue_slot_fill(text, …, state)` — regex first; classifier
    fallback if regex pulled nothing; merge prior state with new fields
    (new wins on presence); clear state and re-enter `handle()` so the
    full validation chain (CB lookup → fuzzy → write) runs.
  - Orchestrator gate: after the existing `pending_confirmation` branch,
    a new `pending_slot_fill` branch routes the next reply to
    `continue_slot_fill` instead of re-classifying from scratch.
- Verify: pytest covers the four owner-named scenarios:
  - `"買 36913 8張" → "122.65"` (price)
  - `"買 36913" → "8張 122.65"` (qty + price)
  - `"36913 8張 122.65" → "買"` (bs)
  - `"8張"` reply when only price was missing — no false price
    extraction.

#### Fix #4 — Task state machine: in-progress vs terminal partition
- Why: `close(status="waiting_user")` was being used in
  `quota`, `unclear`, and `order` handlers — a contradiction (`close`
  sets `ClosedAt = GETDATE()` but `waiting_user` is in-progress).
  `get_active` could miss live tasks whose `ClosedAt` was wrongly set.
- Files: `storage/repos/task.py`, `features/order/handler.py`,
  `features/quota/handler.py`, `features/unclear/handler.py`,
  `tests/test_audit_fixes.py`
- Change:
  - Explicit `IN_PROGRESS_STATUSES = {active, waiting_user}` and
    `TERMINAL_STATUSES = {done, handoff, cancelled, failed}`.
  - `_create` rejects non-in-progress initial status; `_update` rejects
    terminal status (defensive `ClosedAt = NULL`); `_close` rejects
    non-terminal status — all `ValueError`.
  - `_get_active` adds `AND ClosedAt IS NULL`.
  - All callers using `close(status="waiting_user")` switched to
    `update(status="waiting_user", ...)`.
- Verify: 4 new repository-validator tests + sanity test for
  partition disjointness/completeness.

#### Fix #5 — Remove hardcoded DB credentials from `core/config.py`
- Why: defaults of `linebot_db_user="sa" / linebot_db_password="…"`
  are real secrets visible in the repo; missing `.env` should fail
  loud, not silently use them.
- Files: `core/config.py`, `storage/db_as400.py`, `.env`,
  `.env.example` (NEW)
- Change:
  - All credential defaults in `Settings` are now `""`. Pydantic
    validation produces a clear AuthError when the env file is missing.
  - AS/400 settings (`as400_dsn / as400_user / as400_password`) added;
    `db_as400.py` now reads from `settings` instead of hardcoded
    `FSP631 / FSP631`.
  - `.env` filled in locally; `.env.example` checked in with
    `PUT_X_HERE` placeholders only.
- Verify: env_check still connects with real `.env`; a deliberately
  missing `.env` produces ODBC SQL Server login error 18456 (correct).

#### Fix #6 — `continue_confirmation` accepts full CB names, not only codes
- Why: customer who saw the "is this 聯華食 (36913)?" prompt and
  replied with a different full name (e.g. "聯華食可轉債") got the
  generic "沒有讀懂您的回覆" because we only re-tried `find_by_code`.
  Owner wants the same fuzzy logic the first turn uses.
- Files: `features/order/handler.py`, `tests/test_audit_fixes.py`
- Change: after `find_by_code(raw)` misses (and the reply isn't a
  yes/no/numeric pick), `continue_confirmation` calls
  `repo.fuzzy_search_cb(raw)`; single match → `_ask_confirm_single`,
  multi-match → `_ask_choose`. New candidate list is persisted to
  `StateJson` so the customer can keep iterating. No fall-through to
  the legacy "couldn't interpret" message when fuzzy succeeds.
- Verify: pytest mocks `repo` to assert (a) `"是"` short-circuits to
  `handle()` without ever calling fuzzy, and (b) a name-string reply
  triggers `fuzzy_search_cb` and re-saves the candidate list.

---

### 02:30 — Audit P0/P1 round (2026-05-06 owner-constraints)
Single-session sweep through every P0/P1 item in
[`audits/2026-05-06-cbas-linebot-audit-with-owner-constraints.md`].
Each item is a separate sub-entry below.

#### P0.5 — Settlement push only after Teams send succeeds
- Why: handler unconditionally pushed 「您的詢問已轉給結算同仁」 even when Teams URL was unset / send failed → customer was misled
- Files: `integrations/teams_client.py`, `features/settlement/handler.py`
- Change:
  - `teams_client.relay()` now returns `(False, "no_url_configured")` when URL is empty (was `(True, …)`).
  - `settlement/handler.py` branches on `ok`: only the success path pushes 「已轉達結算人員」; failure path pushes a softer "已收到，內部轉送暫時無法完成…" + writes a `HandoffLog` row + emits `SETTLEMENT-FAIL` activity feed.
- Verify: pytest 5/5; new `test_teams_relay_returns_false_when_url_missing`

#### P0.4 — FAQ handler: customer-facing answer must use approved knowledge only
- Why: handler was falling back to `search_history` (chat-history embeddings) for customer answers — owner says history is training material only
- Files: `features/faq/handler.py`
- Change:
  - Removed the History-fallback branch entirely.
  - Below `THRESHOLD_FAQ` (0.75) → straight to `handoff_log` + `HANDOFF_TEXT`.
  - Updated docstring + ANSWER_SYSTEM prompt to call out 「已核可 FAQ」.
  - `search_history` still exists in `features/faq/search.py` for the future learning loop, just not invoked here.
- Verify: pytest 5/5

#### P1.2 — Order: suppress success LINE reply (middle-office handles)
- Why: existing 委託/成交回報系統 already pushes the customer; double-push causes confusion
- Files: `features/order/handler.py`
- Change: on `write_status == "generated"`, NO LINE push. Internal-only `MessageLog(role="system")` audit row instead. Failure path still pushes 「系統暫時無法處理您的委託…」+ closes Task as `handoff` so the case is visible.
- Verify: pytest 5/5

#### Migration 004 — `OrderLog.LineMessageID` + filtered unique index
- Why: needed for P0.1 idempotency and OrderLog uniqueness
- Files: `db/migrations/004_orderlog_idempotency.sql`
- Change:
  - Added column `LineMessageID VARCHAR(100) NULL` to `dbo.OrderLog`.
  - Added filtered unique index `UX_OrderLog_LineMessageID_Generated` on (`LineMessageID`) WHERE `LineMessageID IS NOT NULL AND Status = 'generated'`. So write-failed / dup attempts can coexist, but at most one *successful* CSV per LINE message.
- Verify: applied via `scripts/run_migration.py db/migrations/004_orderlog_idempotency.sql`

#### P0.2 — CSV uniqueness: atomic write + never-overwrite + collision suffix
- Why: same-second two orders for one CUSID could overwrite each other; non-atomic writes risk torn files
- Files: `features/order/handler.py`
- Change:
  - Added `_atomic_write_csv(path, body, encoding)` — writes to a `.csvtmp_*` tempfile in the same directory, then `os.replace` only if the target doesn't exist; raises `FileExistsError` otherwise.
  - Added `_resolve_unique_path(out_dir, cusid, tail)` — returns `{cusid}_{tail}.csv` first, then `_2`, `_3`, … up to 999. Never overwrites.
  - Replaced the bare `path.write_text(...)` block in `handle()` with the helpers.
- Verify: pytest 15/15; new tests `test_atomic_write_creates_file`, `test_atomic_write_refuses_to_overwrite`, `test_atomic_write_cleans_up_tempfile_on_collision`, `test_resolve_unique_path_*`

#### P0.1 — LINE webhook idempotency
- Why: LINE retries the same `events[].message.id` on transient errors; we'd reprocess and write a second CSV / pending row / quota insert
- Files: `storage/repos/message_log.py`, `agent/orchestrator.py`, `intents/router.py`, all six handlers, `features/order/repo.py`
- Change:
  - `message_log.exists_by_line_message_id(...)` — boolean lookup keyed on `LineMessageID`.
  - `orchestrator.handle_user_message` short-circuits at the top if the id was already logged — no more work, no push.
  - `dispatch()` now plumbs `line_message_id` through to every handler signature.
  - `order/handler.py` additionally consults `repo.generated_order_for_message(...)` so even if a duplicate slipped past message-log dedupe, it won't write a second CSV.
  - `repo.insert_order_log(...)` accepts `line_message_id` — saved into the new column.
- Verify: pytest 15/15; new `test_all_handlers_accept_line_message_id`

#### P0.3 + P0.6 — Fuzzy CB lookup + Task.StateJson multi-turn confirmation
- Why: we must never write CSV against an unverified CB code; if exact match fails we should ask before guessing
- Files: `features/order/repo.py`, `features/order/handler.py`, `agent/orchestrator.py`, `storage/repos/task.py`
- Change:
  - **Repo**: added `fuzzy_search_cb(query, limit)` — LIKE on `CodeKey` and `名稱` with ranking that prefers exact → prefix → contains.
  - **Handler `handle()`**: now does exact lookup; on miss it calls `fuzzy_search_cb` and routes to one of three flows:
    - 1 candidate → ask 「您是要 … 嗎？回覆是 / 否 / 其他代號」
    - 2-5 candidates → numbered list 「請回覆 1-N」
    - 0 candidates → ask for the exact code
    All three persist `pending_confirmation` + the candidates into `Task.StateJson`.
  - **Handler `continue_confirmation()`** (new): called by the orchestrator's continuation gate. Parses 是 / 否 / 編號 / 完整代號 and either resumes the order with the confirmed CB, re-asks, or cancels.
  - **Orchestrator continuation gate**: before calling the classifier, if the active task's StateJson has `order.pending_confirmation = true`, route the message straight to `order_handler.continue_confirmation` — bypasses the classifier so 「是」 / 「1」 isn't misread as `unclear`.
  - **task_repo.get_active_state(line_id)** helper returning `(task_id, parsed_state)`.
- Verify: pytest 15/15; new `test_confirm_yes_no_tokens_*`. Manual end-to-end LINE test recommended next session.

#### P1.1 — Document CMoney → CB_Info + freshness check
- Why: CB_Info is the order-validation source-of-truth; it must come from CMoney and be measurably fresh
- Files: `docs/cmoney_cb_info_sync.md` (new), `scripts/env_check.py`
- Change:
  - New `docs/cmoney_cb_info_sync.md` documenting the source, the contract, freshness thresholds, and the TODO sync job (a CMoney pull script using the `cmoney-adox` skill).
  - `env_check.py` now reads `MAX(UpdateDate)` from `dbo.CB_Info`: empty → FAIL, > `CB_INFO_STALE_DAYS` (7) → WARN, otherwise OK.
- Verify: env_check now reports `[OK] CB_Info rows=376; last UpdateDate = 2026-05-04 17:00, age = 1 day, …`

### 02:25 — Inventoried regression coverage (process)
- Why: pytest only had smoke tests; needed actual asserts on the audit fixes
- Files: `tests/test_audit_fixes.py` (new)
- Change: added 9 tests covering atomic CSV write, collision-safe naming, confirmation tokens, Teams-URL-missing returns false, every handler signature accepts `line_message_id`.
- Verify: `pytest -q` — 15 passed (was 5 before this round)

### 00:00 — Created this work log  (process)
- Why: owner asked for an explicit running record of every change going forward
- Files: docs/WORK_LOG.md
- Change: new file with the format spec above
- Verify: n/a

## 2026-05-11 13:53 — Resync CBAS tables into CBAS_LineBot and add daily CB_Info refresh

- Re-synced `CBAS.dbo.LineID`, `CBAS.dbo.Quota_Asking`, and `CBAS.dbo.CB_Info` into `CBAS_LineBot.dbo.*` using `scripts/resync_cbas_tables_to_linebot.py`.
- Created timestamped backup tables under `CBAS_LineBot.dbo` before replacing the target tables: `Backup_LineID_before_resync_20260511_134056`, `Backup_Quota_Asking_before_resync_20260511_134056`, `Backup_CB_Info_before_resync_20260511_134056`.
- Verification counts after sync:
  - `LineID`: CBAS 2588 / CBAS_LineBot 2588.
  - `Quota_Asking`: CBAS 388 / CBAS_LineBot 388.
  - `CB_Info`: CBAS 380 / CBAS_LineBot 380.
  - `CB_Info.MAX(UpdateDate)`: both sides `2026-05-08 17:00:07.320000`.
- Added `features/cmoney_sync/repo.py` and scheduled `cb_info_sync_daily` from the Admin APScheduler at 17:10 Asia/Taipei.
- Admin health now exposes `scheduler_next_runs`, showing both `as400_sync_daily` and `cb_info_sync_daily`.
- Routing review: runtime repositories use `storage.db_linebot` / `settings.linebot_db_conn_kwargs` for LineBot-owned tables (`LineID`, `Quota_Asking`, `CB_Info`, FAQ, orders, settlement, logs, monitor notification logs). Remaining CBAS references are intentional upstream/legacy reads: `cmoney_sync` reads `CBAS.dbo.CB_Info` only to refresh the LineBot copy; 133008/105070 monitor repo reads `CBAS.dbo.RPT_Monitor`; AS/400 remains authoritative for customer master and holdings.
- Verification passed:
  - `py_compile` for changed Python files and resync script.
  - Manual `CB_Info` sync smoke returned 380 inserted / 380 target rows.
  - Admin restart OK; `/health` showed `cb_info_sync_daily` next run.
  - Full `scripts/uat_preflight.ps1` ended `[uat_preflight] OK`.
- No secrets were printed or written to docs.

