# CBAS LineBot Phase-1 Admin Dashboard Roadmap

> **For Hermes:** Use subagent-driven-development skill if this plan is implemented task-by-task later.

**Goal:** Build the first-phase Admin dashboard skeleton so UAT operators can manage binding, quota, FAQ learning review, customer inventory lookup context, order/relay monitoring, 133008/105070 monitor status, and system health from tabbed pages.

**Architecture:** Keep the current FastAPI Admin app as the control console. The first formal-test scope is intentionally operational: CSV order audit, quota inquiry recording/reply, FAQ-learning capture, customer binding, and 133008/105070 formal monitoring. Customer inventory is wired to AS/400 `FSPFLIB.ASPROD` for non-zero `STORQTY` holdings and TCRI context. Available-quota formula v2 is implemented: normal guaranteed securities are unrestricted/TCRI1-4, 板信/陽信 guaranteed securities count as TCRI5, TCRI5-9 combined cap is 50% of total holdings, and TCRI6-9 combined cap is 15%. Guarantee/secured status is taken from CMoney-sourced MSSQL `dbo.CB_Info.[債券擔保情形]` when available. Settlement relay automation is deferred until FAQ/intent quality is mature enough to avoid noisy backend reviews.

**Tech Stack:** FastAPI, existing `src/cbas_linebot/api/admin_app.py`, existing feature routers under `src/cbas_linebot/features/*/admin.py`, single HTML dashboard template at `src/cbas_linebot/api/templates/dashboard.html`, MSSQL via existing repository helpers.

---

## Product Modules / Big Buckets

### A. 身分綁定與客戶識別

Scope:
- LINE ID ↔ CUSID binding.
- Pending identity verification review.
- Already-bound guard.
- Binding status query support.
- Admin approve/reject/delete pending identity.

Current state:
- Existing Admin first page already has unbound LINE users, pending identity records, manual search/bind, push preferences.
- Round-4 fixes added deterministic binding-status handling and already-bound duplicate guard.

Phase-1 dashboard need:
- Keep as Dashboard / Overview first tab.
- Show unbound count, pending count, bound customer search, and recent identity events.

### B. 下單流程

Scope:
- Natural-language order slot filling.
- CB_Info security resolution.
- Fuzzy candidate confirmation.
- Final confirmation.
- CSV generation and OrderLog audit.
- Retry/idempotency and cancellation.

Current state:
- Existing order flow works mechanically; recent UAT fixes improved compact candidate reply such as `24672 @350`.

Current dashboard state:
- Orders tab now shows recent OrderLog rows, CSV path/status/customer/security/side/quantity/price, and a detail panel.
- Remaining later work: deeper filters by CUSID/status/date, failed-CSV retry, and pending-confirmation drilldown.

### C. FAQ / Knowledge Base

Scope:
- Approved FAQ answering.
- Safe fallback/handoff.
- FAQ hit-rate and low-confidence logging.
- Human review workflow: approve/edit/reject.
- Word/PPT/review-file import.
- Raw chat is learning-only, not production truth.

Current state:
- Active FAQ corpus is maintained in `learning_material/FAQ/cbas_faq_learning_final.md`; embeddings are rebuilt from `learning_material/FAQ/cbas_faq_embedding_corpus.jsonl`. Old raw chat/history/RAG sources are archived outside the active project tree.
- FAQ quality still needs later improvement.

Phase-1 dashboard need:
- FAQ Learning tab.
- Daily conversation review candidates from today’s MessageLog.
- Operator can see possible questions and proposed/blank answer fields.
- Later: save draft, edit answer, approve to active FAQ, reject, link source messages.

### D. 額度詢問

Scope:
- Customer asks whether a code/name has quota.
- Security resolver shared with order.
- Quota inquiry log and manual add/delete.
- Admin response workflow: operator inputs actual approved quantity and replies by LINE.

Current state:
- Existing dashboard has quota tape: today, 14-day summary/detail, manual add.
- Customer inventory lookup is wired to AS/400 `FSPFLIB.ASPROD`:
  - filter: `STORQTY <> 0`
  - customer filter: `CUSID`
  - group by: `CBCODE` / security code
  - joins:
    - `ASBDEM` for CB/security name
    - `ASTCRI` for `TCRICD`, `CREDITR`, `RISK`, `LIMIVAL`
  - Admin endpoint: `GET /api/customer/inventory?cusid=...&security_code=...`
  - Available-quota formula v2 is implemented for Admin/API:
  - Normal guaranteed securities: unrestricted / effective TCRI 1-4.
  - 板信銀行 or 陽信銀行 guaranteed securities: effective TCRI 5.
  - TCRI 5-9 combined cap: 50% of customer total current `STORQTY`.
  - TCRI 6-9 combined cap: 15% of customer total current `STORQTY`.
  - Asked TCRI 5 uses remaining TCRI 5-9 quota.
  - Asked TCRI 6/7/8/9 uses `min(remaining_5_9, remaining_6_9)`.
  - Guaranteed-security detection uses CMoney-sourced `dbo.CB_Info.[債券擔保情形]` as the authoritative source when present; keyword fallback is retained only for missing CMoney values.
- Quota inquiry dashboard support:
  - Existing `dbo.Quota_Asking` is used for the customer inquiry queue.
  - Admin quota tab shows recent 14-day inquiry summary by security: ask count, total requested 張數, customer count, and latest date.
  - Admin quota tab shows recent inquiry rows with customer message text; clicking a row pre-fills CUSID/security and opens the live ASPROD inventory + suggested-quota decision.
  - Demo rows can be seeded with `scripts/seed_demo_quota_asks.py` and are identifiable by `Chat LIKE 'DEMO-HERMES:%'`.

Current dashboard state:
- Customer Inventory & Quota tab shows ASPROD grouped holdings, TCRI distribution, v2 formula groups, recent two-week inquiries, security summary, and manual inquiry add.
- `POST /api/quota/respond` can push an operator-approved quota quantity to the bound LINE user and updates `Quota_Asking` only after push success.
- Remaining formal test: run one live bound-user LINE quota inquiry end-to-end in production environment.

### E. Settlement / 交割 / 履約 / 轉達 Teams

Scope:
- Customer asks settlement/履約/轉達 questions.
- Required field collection.
- Teams relay.
- Customer can only be told “已轉達” after Teams success.
- Failed relay should be logged/alerted, not masked as success.

Current state:
- Settlement admin router exists at `/api/relays`.

Phase-1 dashboard need:
- Teams / Settlement tab with recent relay rows and statuses.
- Later: retry/resolve buttons.

### F. 133008 / 105070 狀態監控與 Teams 通知

Scope:
- Monitor CBAS/RPT_Monitor status codes 133008 and 105070.
- Send Teams/Power Automate alerts.
- Deduplicate notifications.
- Daily cutoff/reset.
- Worker health and last-run status.

Current state:
- Admin monitor endpoints and UI are live for manual check, dry-run, and formal Teams send.
- Power Automate URLs are stored only in `.env` (`[REDACTED]` in docs).
- Notification success is logged in `dbo.MonitorNotification` with same-day idempotency.
- Bot process now starts the monitor scheduler together with LineBot. The scheduler runs 133008/105070 checks only during 08:35-13:30.

Current dashboard state:
- Monitor tab has cards for 133008 and 105070 with check, Teams dry-run, formal send, payload preview, and notification log.
- Teams confirmation writeback to Admin is intentionally deferred; Teams group-chat history is enough for the first formal test.

### G. Admin 後台

Scope:
- Single operator console.
- Tabs by function.
- Audit drilldown: MessageLog, LLMRun, Task, ToolCall.
- Manual notes / retry / resolve later.

Phase-1 dashboard need:
- Tabbed UI skeleton:
  1. Dashboard / Overview
  2. FAQ Learning
  3. Customer Inventory & Quota Context
  4. Orders
  5. Teams / Settlement
  6. 133008 / 105070 Monitor
  7. System / Logs

### H. 資料同步 / Master Data / DB schema

Scope:
- CB_Info from CMoney.
- Customer master / binding source.
- Quota data source.
- Inventory source.
- RPT_Monitor / AS400 / CBASPROD source.
- Freshness/last_sync_at and stale-data behavior.

Phase-1 dashboard need:
- System tab still needs richer source freshness indicators.
- Inventory/quota source is no longer placeholder: ASPROD + ASTCRI + CMoney CB_Info are wired for the current formula.
- Remaining work: surface CMoney/AS400/RPT_Monitor freshness and stale-data warnings in System tab.

### I. 營運部署 / UAT / 監控 / Log / Health Check

Scope:
- Bot/admin/tunnel process status.
- Health endpoints.
- restart scripts.
- uat_preflight/env_check.
- rollback and work log.

Phase-1 dashboard need:
- System tab with health check links and recent audit rows.

---

## First Formal-Test Priority

1. Keep live Overview functions working: binding, readonly customer details, and three preference switches.
2. Keep order CSV workflow and OrderLog audit visible in the Orders tab.
3. Keep quota inquiry recording and Admin-approved LINE quota reply working.
4. Capture unresolved questions for FAQ learning; production FAQ promotion still requires owner review.
5. Run 133008/105070 monitors automatically with LineBot during 08:35-13:30 and keep manual Admin check/dry-run/formal-send controls.
6. Defer Settlement relay automation until FAQ/intent quality is mature enough to avoid noisy backend review.
7. Use `docs/CBAS_LineBot_Formal_UAT_Preflight.md` and `scripts/uat_preflight.ps1` before formal testing.

---

## Implementation Notes

- Inventory tab uses `ASPROD` for open/non-zero customer holdings. Available-quota formula v2 is implemented from Ethan's rule: normal guaranteed unrestricted, 板信/陽信 guaranteed as TCRI5, TCRI5-9 cap 50%, TCRI6-9 cap 15%, and asked TCRI6-9 uses the smaller remaining quota between both caps. Guarantee status comes from CMoney `CB_Info.[債券擔保情形]` when available.
- Quota tab uses `dbo.Quota_Asking` for recent inquiry queue and 14-day summary. Clicking an inquiry pre-fills CUSID/security and calls the same inventory/quota API.
- Do not expose credentials from `.env` or monitor notification settings in UI/logs/docs. Legacy `ON_THE_WAY_*` folders have been moved outside the active project tree; current monitor runtime is the integrated scheduler under `src/cbas_linebot/features/monitors/`.
- Do not promote FAQ candidates automatically. Dashboard should show draft/review rows; production active FAQ requires approve/edit/reject workflow.
- Do not answer inventory/quota from model inference. Inventory and quota must come from confirmed backend tables.
- Keep tab labels business-oriented so UAT users can navigate without knowing code internals.
