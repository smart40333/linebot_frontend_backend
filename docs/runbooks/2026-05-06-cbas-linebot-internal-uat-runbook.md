# CBAS LINE Bot — Internal UAT Runbook & Staging Checklist

**Status:** Ready for **internal UAT** only.
**Not yet:** customer-facing production launch.

**Owners:** wayne.huang (engineering), CBAS 中台同仁 (UAT testers).
**Last updated:** 2026-05-06.

> Read this top-to-bottom before any UAT session. Anything below that
> says “must” / “required” is non-negotiable for this stage. If a check
> fails, fix it and re-run §3 before proceeding to §4.

---

## 1. UAT scope

In scope:
- **Internal test LINE accounts only.** All tester LineIDs MUST be
  pre-bound in the dev DB to test CUSIDs (`E_UAT*`) or remain unbound
  to exercise the binding flow. Any production LineID surfacing in UAT
  is a stop-everything event — abort, audit logs, fix the binding before
  resuming.
- Order flow → CSV file generation **only**. CSV is the existing handoff
  to the middle-office; UAT does not change that contract. The bot
  itself MUST NOT push the order to brokerage / AS400 / any downstream
  trading system directly.
- CSV output **must** be redirected to a staging directory (e.g.
  `D:\Claude_Code\Hermes\LineBot\csv\uat`). The production `csv/` root
  is off-limits for UAT.
- Teams relay (settlement) **must** target either a test channel or a
  channel explicitly approved by 結算組 / ops. If unset, the failure
  path is what the customer sees — that is acceptable for UAT but must
  be explicitly documented per session.

Out of scope:
- Real customer LineIDs of any kind. The friend-add / binding QR flow
  for customers must NOT be advertised during UAT.
- Direct order submission. The bot continues to be a CSV producer.
- Any change to FAQ / order / settlement logic.
- Public exposure of the admin app (8002). Admin stays on the LAN only.

---

## 2. Environment checklist

The repo reads everything from `.env` at `D:\Claude_Code\Hermes\LineBot\.env`.
**Never** commit secrets to git, README, this runbook, the work log, or
any report. Below are the keys that matter for UAT — values are
illustrative only.

| Key | UAT requirement | Notes |
|---|---|---|
| `ENV` | `staging` (or `uat`) | Free-form; used for log tagging only |
| `LINE_CHANNEL_SECRET` | **Test channel secret** (must NOT be the production channel) | Verify with the LINE Developers console: channel display name should clearly say `TEST` / `STAGING` / `UAT` |
| `LINE_CHANNEL_TOKEN` | Test channel access token | Same channel as above |
| `LINE_VERIFY_SIGNATURE` | `true` | The only acceptable override is short-lived local-dev work; never `false` for UAT or staging |
| `OPENAI_API_KEY` | present and valid | Classifier + FAQ phrasing depend on it |
| `OPENAI_CHAT_MODEL` | `gpt-4o` (default) | Lower if cost is a concern; do NOT swap to a model the prompts have not been tested against |
| `OPENAI_CHEAP_MODEL` | `gpt-4o-mini` (default) | Used by the classifier; same caveat |
| `LINEBOT_DB_SERVER` / `LINEBOT_DB_NAME` / `LINEBOT_DB_USER` / `LINEBOT_DB_PASSWORD` | Point to a **DB allowed to receive UAT writes**. Production CBAS_LineBot may be acceptable IF AND ONLY IF UAT only writes test-marker rows (`U_UAT_*`, `E_UAT*`, `DRY_RUN_TEST` / `UAT_TEST`) | Confirm the host with DBA before each session |
| `CBAS_DB_*` | Read-only; legacy data | UAT must not write here |
| `AS400_DSN` / `AS400_USER` / `AS400_PASSWORD` | Identity sync only; UAT typically does not exercise this | If AS400 is used, ensure the test CUSIDs exist there |
| `CSV_OUTPUT_PATH` | **Must be a staging/test folder** — e.g. `D:\Claude_Code\Hermes\LineBot\csv\uat` | Verify by inspection before launch. If empty / pointing at `csv/` root, abort. |
| `CSV_ENCODING` | `cp950` (default) | Matches middle-office contract |
| `TEAMS_RELAY_URL` | Test channel webhook OR empty | If set to a production channel, **flag the risk explicitly in the session log and get sign-off from ops first**. If empty, settlement will exercise the failure path (acceptable, but tell testers what to expect) |
| `BOT_HOST` / `BOT_PORT` | `127.0.0.1:8000` for UAT (LAN-only) | Do not bind to `0.0.0.0` unless explicitly approved |
| `ADMIN_HOST` / `ADMIN_PORT` | `127.0.0.1:8002` | Same — never expose externally |
| `ADMIN_URL` | `http://127.0.0.1:8002` | Used by the bot to notify admins |

Verification (no secret values printed). Either `cmd.exe` or PowerShell:

**cmd.exe (one-liner):**
```bat
cmd.exe /c "cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src && D:\miniconda3\envs\cbasenv\python.exe -m cbas_linebot.core.config_print"
```

**PowerShell:**
```powershell
Set-Location D:\Claude_Code\Hermes\LineBot
$env:PYTHONPATH = 'D:\Claude_Code\Hermes\LineBot\src'
& 'D:\miniconda3\envs\cbasenv\python.exe' -c @'
from cbas_linebot.core.config import settings
print("ENV", settings.env)
print("CSV", settings.csv_output_path)
print("LINE_VERIFY", settings.line_verify_signature)
print("TEAMS_URL_SET", bool(settings.teams_relay_url))
print("LINE_SECRET_SET", bool(settings.line_channel_secret))
print("LINE_TOKEN_SET", bool(settings.line_channel_token))
print("OPENAI_KEY_SET", bool(settings.openai_api_key))
'@
```

The CSV path printed above must include `uat` / `staging` / `test`. The
`*_SET` lines print booleans only — never the secret value itself. For a
fully automated check, run [`scripts/uat_preflight.py`](#3-pre-uat-verification-commands) (next section).

---

## 3. Pre-UAT verification commands

Steps 1–4 must pass; step 5 is optional/manual (it writes test-marker
rows to the live DB and is therefore opt-in). Run in order; do not start
UAT if any of steps 1–4 fail.

| # | Command | Pass criterion |
|---|---|---|
| 1 | `PYTHONPATH=src python3 -m py_compile $(find src -name '*.py') $(find tests -name '*.py')` | no compile errors |
| 2 | `cmd.exe /c "cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src && D:\miniconda3\envs\cbasenv\python.exe -m pytest -q"` | pytest must pass with **0 failures**; latest known at this revision: **85 passed** |
| 3 | `cmd.exe /c "cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src && D:\miniconda3\envs\cbasenv\python.exe scripts\env_check.py"` | all 6 checks `[OK]`; CB_Info rows > 0 and age within `CB_INFO_STALE_DAYS` (7) |
| 4 | `cmd.exe /c "cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src && D:\miniconda3\envs\cbasenv\python.exe scripts\uat_preflight.py"` | Verdict **GO** or **WARN** (exit code 0). Verdict **NOGO** (exit 1) means a UAT-blocking config issue — fix it before proceeding. Read-only: no DB writes, no CSV writes, no secret values printed (only `set` / `missing` flags). |
| 5 | *(optional, manual only)* `cmd.exe /c "cd /d D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=D:\Claude_Code\Hermes\LineBot\src && D:\miniconda3\envs\cbasenv\python.exe scripts\verify_db_dedupe_race.py"` | A: PASS, B: PASS — **Note:** this writes test-marker rows to live `MessageLog` and `OrderLog`. Markers (`U_DRY_DB_RACE_*`, `m_db_race_*`, `CUSID='E_DRYRUN'`, `Content='DRY_RUN_DB_DEDUPE_TEST'`) are listed in [`db-integration-report.md`](../reports/2026-05-06-cbas-linebot-db-integration-report.md). DBA-only cleanup SQL is in §1 of that report. |

If #3 reports `CB_Info stale` (WARN), CMoney sync is overdue — fix
upstream before going on with order-flow UAT. WARN does not auto-fail
env_check; it is the operator’s call.

---

## 4. UAT test matrix

Each row is a manual scenario. Tester logs the actual reply + any
generated CSV path + the resulting `Task` row’s `TaskID` / `Status`.
Use a fresh test LineID for each session if possible to keep traces clean.

### A. 身分未綁定 (unbound identity)

| Step | Input | Expected |
|---|---|---|
| A1 | Unbound LineID asks `買 36913 8張 122.65` | Bot pushes `PROMPT_NOT_BOUND` (請先傳「您的姓名 開戶 Email」). No CSV. `Task.Status='waiting_user'`. |
| A2 | Same LineID asks `我的額度還有多少` | Bot does NOT execute a quota lookup; routes to identity / handoff path. |
| A3 | Same LineID asks an FAQ question | FAQ handler may answer; do NOT exercise sensitive flows for unbound users. |
| A4 | Send `王小明 abc@example.com` | Identity intake runs; admin gets a `notify_unbound` (already triggered) and the binding worker matches. |

Pass: every sensitive flow is gated until binding succeeds.

### B. FAQ approved-only

| Step | Input | Expected |
|---|---|---|
| B1 | Question matching an approved FAQ (score ≥ 0.75) | Phrased answer pushed; `Task.Status='done'`. No `search_history` call (verified statically by `tests/test_e2e_dry_run.py::test_E_faq_handler_does_not_import_search_history` and at runtime by the `_E_*` tests). |
| B2 | Question with no good FAQ match (score < 0.75) | `HANDOFF_TEXT` pushed; `HandoffLog` row created with `reason='FAQ low confidence …'`; `Task.Status='handoff'`. |
| B3 | Off-topic / random message | Classifier returns `unclear`; unclear handler pushes the clarify prompt. |

Pass: B1 answers, B2/B3 hand off, **never** falls back to chat-history search.

### C. 下單 all-in-one

| Step | Input | Expected |
|---|---|---|
| C1 | `買 36913 8張 122.65` from a bound test LineID | One CSV in `CSV_OUTPUT_PATH` named `<CUSID>_<tail>.csv`; `OrderLog` row with `Status='generated'`; `Task.Status='done'`. **No customer push** mentioning 已下單／已送出委託／委託成功／下單成功／已轉達／CSV — middle-office owns that notification. |
| C2 | Inspect CSV body (cp950) | Header row + one data row + `END`. CUSID, code 36913, B, 8, 122.65, 13-digit serial. |

Pass: exactly one CSV in the staging folder, no success-text push.

### D. 下單 multi-turn slot fill

| Step | Input | Expected |
|---|---|---|
| D1 | `買 36913 8張` (price missing) | Bot pushes the missing-fields prompt; `Task.Status='waiting_user'`; `StateJson.order.pending_slot_fill=true`; `missing_fields` includes `價格`. **No CSV.** Task **must not** be closed (`ClosedAt` IS NULL). |
| D2 | `122.65` from same LineID | Slot-fill continuation merges; one CSV produced; `Task.Status='done'`. |
| D3 | If tester replies anything ambiguous in D2 (e.g. `8張`) | Bot re-asks for the same missing fields; still no CSV. |

Pass: state survives across turns; CSV produced exactly once at D2.

### E. Fuzzy CB confirmation

| Step | Input | Expected |
|---|---|---|
| E1 | `買 聯華食可轉債 8張 122.65` (no exact code match) | Bot lists candidate(s) and asks for confirmation; `Task.Status='waiting_user'`; `StateJson.order.pending_confirmation=true`. **No CSV.** |
| E2 | Reply `是` (single candidate) or `1` (multi) or full code `36913` | Order resumes with the chosen CB; one CSV produced. |
| E3 | Reply with a different name like `統一企業可轉債` | Fresh `fuzzy_search_cb` runs; new candidate list saved; bot re-asks. **No CSV.** |
| E4 | Reply `否` / `取消` | `Task.Status='cancelled'`; bot acknowledges; no CSV. |

Pass: CSV is gated on confirmation; no auto-pick.

### F. Duplicate LINE retry

If the LINE webhook simulator (e.g. ngrok replay or a curl into the
local `/webhook/line-bot`) is available:

| Step | Input | Expected |
|---|---|---|
| F1 | Two webhook deliveries with the same `events[0].message.id` and matching signature | First runs the full pipeline; second short-circuits at `claim_user_message`. No second CSV. No second `Task` update. No second push. |

If manual replay is impractical, cite the automated coverage:
- `tests/test_audit_fixes.py::test_duplicate_webhook_short_circuits_before_side_effects`
- `tests/test_e2e_dry_run.py::test_A_duplicate_line_retry_zero_side_effects`
- `tests/test_webhook_smoke.py::test_duplicate_event_dedupes_at_orchestrator_layer`
- `scripts/verify_db_dedupe_race.py` (DB-level)

These together prove dedupe at the orchestrator, the FastAPI route, and
the storage engine. F1 is therefore optional in manual UAT.

### G. Settlement (Teams)

| Step | Input | Expected |
|---|---|---|
| G1 | `我明天要繳多少交割款` with a working `TEAMS_RELAY_URL` (test channel) | `SettlementRelay.TeamsStatus='sent'`; bot pushes 「您的詢問已轉達結算同仁，他們會盡快與您確認，謝謝您的耐心。」 `Task.Status='handoff'`. |
| G2 | Same input with `TEAMS_RELAY_URL=""` | `SettlementRelay.TeamsStatus='failed'`; bot pushes the softer 「目前內部轉送暫時無法完成…」 reply; `HandoffLog` row created; `Task.Status='handoff'`. **MUST NOT** push 「已轉達」 / 「已轉給」. |
| G3 | Same input with TEAMS URL deliberately unreachable | Same as G2. |

Pass: 「已轉達」 only ever appears when Teams accepted the relay.

### H. Quota inquiry

| Step | Input | Expected |
|---|---|---|
| H1 | `36913 還能買幾張` from a bound LineID | Quota handler creates / updates a `Quota_Asking` row; bot acknowledges receipt — does NOT auto-approve any quota. |
| H2 | Quota request without a code | Bot asks for the code or routes to handoff; no row is created without a code. |

Pass: bot never grants quota itself.

---

## 5. Data governance

Hard rules:
- No real customer 個資 (CUSNAME, CUSID, real CB positions) is to appear
  in this runbook, the work log, reports, screenshots shared in chat,
  or any commit message.
- `learning_material/chats/*.csv` and any historical trading CSV are
  **not** to be committed. Confirm `.gitignore` covers them before
  starting UAT (`csv/`, `learning_material/`).
- Test data must use the markers below so DBAs / engineers can clean
  up unambiguously:

| Field | UAT marker |
|---|---|
| `LineID` | `U_UAT_*` (e.g. `U_UAT_001`, `U_UAT_wayne`) |
| `CUSID` | `E_UAT` (or numbered: `E_UAT01`, `E_UAT02`) |
| `CUSNAME` | `UAT_TEST` |
| `LineMessageID` (if synthetic) | `m_uat_<run_id>_<seq>` |
| `Content` (synthetic message bodies) | `DRY_RUN_TEST` or `UAT_TEST` |

- UAT-generated CSVs go into `csv\uat\` only. After each session,
  archive (zip + move to a dated folder under `csv\uat\archive\YYYY-MM-DD\`)
  or delete. Never copy into `csv\` root.
- Secrets:
  - Never paste `.env` contents into chat / docs / commits.
  - Never log `LINE_CHANNEL_TOKEN`, `OPENAI_API_KEY`, `TEAMS_RELAY_URL`,
    or DB passwords. The codebase already redacts these from default
    log paths — keep it that way.
  - If a secret leaks, rotate it immediately and record the rotation
    (without the new value) in the session log.

---

## 6. Rollback / stop procedure

Standard process when something goes wrong or when the UAT window ends.

### 6.1 Stop the running bot

```powershell
# Find the uvicorn / python process bound to BOT_PORT (default 8000)
netstat -ano | findstr :8000
taskkill /PID <pid> /F
```

If you started the bot via `python -m cbas_linebot.cli.run_bot`, Ctrl+C
in that terminal is the preferred stop. The admin app (port 8002) has
the same procedure.

### 6.2 Pause the webhook (LINE side)

In the LINE Developers console for the **test** channel:
1. Channel settings → Messaging API → Webhook URL → toggle **Use webhook = OFF**.
2. (Optional) Replace the URL with `https://example.invalid/disabled` to
   guarantee no delivery while you investigate.

This stops new traffic without bouncing the bot process — useful when
you want to keep the process up to inspect logs.

### 6.3 Confirm CSV generation has stopped

```powershell
# Watch the UAT CSV folder; no new files should appear after the stop:
Get-ChildItem D:\Claude_Code\Hermes\LineBot\csv\uat -Recurse |
  Sort-Object LastWriteTime -Descending |
  Select-Object -First 10 FullName, LastWriteTime
```

If new files keep appearing, the bot is still serving — return to 6.1.

### 6.4 Revert to the prior system

UAT does not replace any production system. There is no live cutover to
revert. If the bot misbehaves:
1. Run §6.1 + §6.2 (stop bot + pause webhook).
2. Tell testers: "UAT paused — please resume manual workflow with
   middle-office for now."
3. File the issue, then run §3 (full pre-UAT verification) before
   resuming.

### 6.5 Inspect recent errors

```powershell
# Tail the most recent bot log (path depends on your shell wrapper):
Get-Content -Wait D:\Claude_Code\Hermes\LineBot\logs\bot.log -Tail 200
```

If logs aren’t persisted, run the bot in a foreground terminal so
`logging` writes to stdout. Look for `ERROR` / `Exception` / `dedupe`
/ `relay` / `crash`.

For DB-side state:
```sql
SELECT TOP 50 TaskID, LineID, Status, Summary, UpdatedAt
FROM dbo.Task
WHERE LineID LIKE 'U_UAT_%'
ORDER BY UpdatedAt DESC;

SELECT TOP 50 OrderLogID, CUSID, SecurityCode, BS, Quantity, Price,
       Status, Error, CreatedAt
FROM dbo.OrderLog
WHERE CUSID LIKE 'E_UAT%'
ORDER BY CreatedAt DESC;

SELECT TOP 50 RelayID, CUSID, TeamsStatus, CreatedAt, SentAt
FROM dbo.SettlementRelay
WHERE CUSID LIKE 'E_UAT%'
ORDER BY CreatedAt DESC;
```

Do **not** SELECT customer rows during UAT triage.

---

## 7. Go / No-Go checklist

Tick every box before starting a session. Anything unticked → No-Go.

- [ ] `scripts/uat_preflight.py` (§3 step 4) reports verdict **GO** or **WARN** with exit code 0. **NOGO** is a hard blocker — fix the offending row, do not start UAT.
- [ ] `pytest -q` from §3 passes with **0 failures** (latest known at this revision: 85 passed).
- [ ] `scripts/env_check.py` reports **6/6 OK**, including CB_Info `[OK]` (not WARN, not FAIL).
- [ ] CB_Info row count > 0 and last `UpdateDate` is within the last 7 days.
- [ ] `CSV_OUTPUT_PATH` resolves to a UAT / staging folder, **never** to the production `csv/` root.
- [ ] LINE channel ID and display name are clearly the **test / staging / UAT** channel — confirmed in the LINE Developers console.
- [ ] `TEAMS_RELAY_URL` is either empty (failure path expected) or pointed at the explicitly approved test channel; risk noted in the session log.
- [ ] Admin app is bound to `127.0.0.1` only — `netstat -ano | findstr :8002` shows no public bind.
- [ ] No hardcoded secrets in `core/config.py` (all values default to empty; secrets come from `.env`). `Grep` for the obvious ones to be sure.
- [ ] Order success path in `features/order/handler.py` does NOT push customer-facing success text — i.e. the `if write_status != "generated"` push branch is the only push (verified by `tests/test_e2e_dry_run.py::test_B_*`).
- [ ] Settlement failure path does NOT use 「已轉達」 / 「已轉給」 wording (verified by `tests/test_e2e_dry_run.py::test_F_settlement_teams_failure_does_not_claim_relayed`).
- [ ] FAQ handler does not import or call `search_history` (verified by `tests/test_e2e_dry_run.py::test_E_*` runtime + static checks).
- [ ] Tester roster + their test LineIDs documented for the session, with explicit acknowledgement that no real customer LineID is allowed.
- [ ] Stop / pause procedure (§6) is open in a second window so the on-call engineer can act fast.

---

## 8. What this runbook does NOT certify

- **Production readiness for real customers.** That requires at minimum:
  - A formal security review of the admin app exposure boundary.
  - Customer-facing legal / compliance review of every static reply
    (識別資料蒐集、結算話術、handoff 同意條款).
  - A reviewed CMoney → CB_Info refresh job running on a schedule, with
    alerting when freshness slips.
  - A tested rollback plan to a known-good version.
  - Sign-off from CBAS 中台 on the CSV contract under realistic load.
- **Continuous availability.** UAT may be paused / restarted at any
  time. There is no SLA.
- **Capacity / soak.** Load testing is not in scope of this runbook.

When the above items are complete, a separate production-launch runbook
(not this file) will supersede this one.
