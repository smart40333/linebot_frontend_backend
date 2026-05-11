# CBAS LINE Bot — DB Integration + HTTP Smoke Report

**Date:** 2026-05-06
**Owner:** wayne.huang
**Scope:** Validate at the boundaries that the 13:30 mock-LINE / mock-Teams
E2E run could not reach: real MSSQL filtered unique indices, real FastAPI
webhook routing through `bot_app`, and the env-check freshness gate.
No mocks for the DB tests — they hit the live `CBAS_LineBot` database
but write only test-marker rows.

---

## 1. Live DB writes — yes (test-marker rows only)

The DB-backed verification step DOES insert real rows so the filtered
unique index is exercised by the storage engine itself, not by code that
mimics it.

### Test markers (DBA-greppable)

| Field | Value |
|---|---|
| `LineID` | `U_DRY_DB_RACE_<run_id>` |
| `CUSID` | `E_DRYRUN` |
| `CUSNAME` | `DRY_RUN_TEST` |
| `LineMessageID` | `m_db_race_<run_id>_A` (MessageLog) / `_B` (OrderLog) |
| `Content` | `DRY_RUN_DB_DEDUPE_TEST` (MessageLog) |
| `SourceMessage` | `DRY_RUN_DB_DEDUPE_TEST` (OrderLog) |
| `run_id` | timestamp `YYYYMMDDHHMMSS`; this run = `20260506122348` |

To clean up later (DBA-only — script does NOT auto-delete):

```sql
DELETE FROM dbo.MessageLog
WHERE Role='user'
  AND LineMessageID LIKE 'm_db_race_%_A'
  AND CUSID='E_DRYRUN' AND CUSNAME='DRY_RUN_TEST'
  AND Content='DRY_RUN_DB_DEDUPE_TEST';

DELETE FROM dbo.OrderLog
WHERE LineMessageID LIKE 'm_db_race_%_B'
  AND CUSID='E_DRYRUN' AND CUSNAME='DRY_RUN_TEST'
  AND SourceMessage='DRY_RUN_DB_DEDUPE_TEST';
```

No production rows were read or printed. No secrets are reproduced in this
report (DB host omitted; see `.env`).

---

## 2. Test A — MessageLog atomic webhook claim race

**Source:** `scripts/verify_db_dedupe_race.py::test_a_messagelog_race`
**Index:** `UX_MessageLog_LineMessageID_User`
(filtered unique on `LineMessageID WHERE Role='user'`, migration 005).

| Step | Result |
|---|---|
| Two concurrent `_claim_user_message` calls (ThreadPoolExecutor, max_workers=2) with the SAME `LineMessageID` | one `(message_id, False)`, one `(None, True)` |
| `SELECT COUNT(*) FROM MessageLog WHERE LineMessageID=? AND Role='user'` | `1` |
| Outcome | **PASS** — the storage engine, not our code, is the dedupe gate |

Console:
```
results: winners=1 losers=1
DB rows for Role=user, LineMessageID=m_db_race_20260506122348_A → 1
[OK] exactly 1 winner, 1 duplicate, 1 row in DB
```

---

## 3. Test B — OrderLog filtered unique index

**Source:** `scripts/verify_db_dedupe_race.py::test_b_orderlog_unique_index`
**Index:** `UX_OrderLog_LineMessageID_Generated`
(filtered unique on `LineMessageID WHERE Status='generated'`, migration 004).

Three sequential inserts with the same `LineMessageID`:

| # | Status | Expected | Actual |
|---|---|---|---|
| 1 | `generated` | accepted | accepted |
| 2 | `generated` | rejected (`IntegrityError 23000`, `UX_OrderLog_LineMessageID_Generated`) | rejected (matched error) |
| 3 | `write_failed` | accepted (allowed to coexist with `generated` by design — the write_failed row never owned a CSV) | accepted |

Final counts for that `LineMessageID`:
- `generated` rows = **1**
- total rows = **2** (1 generated + 1 write_failed)

**PASS** — the index protects the customer-facing CSV without blocking
the system from logging a separate failure event.

---

## 4. HTTP webhook smoke (FastAPI)

**Source:** `tests/test_webhook_smoke.py` — 8 tests, all passing.

| Case | Assertion | Result |
|---|---|---|
| `/health` returns 200 with `status="ok"` | health endpoint live | PASS |
| Valid signature + text message | `orchestrator.handle_user_message` called once with the right `(line_id, text, line_message_id)` | PASS |
| Invalid signature | response 200 (LINE protocol expects 200) **but** orchestrator NOT invoked | PASS |
| Non-message event (e.g. `follow`) | orchestrator NOT invoked | PASS |
| Non-text message (sticker / image) | orchestrator NOT invoked | PASS |
| Same `line_message_id` delivered twice | claim called both times; classifier + dispatch each ran exactly once (orchestrator dedupe path) | PASS |
| `line_verify_signature=False` (dev only) | request passes through to orchestrator | PASS |
| `line_verify_signature=True` but secret unset | `verify_signature(...)` returns `False` (fail closed) | PASS |

Critically, the duplicate test exercises the orchestrator-level dedupe
through the FastAPI route — the path real LINE traffic takes.

---

## 5. CB_Info freshness — mocked-cursor unit tests

**Source:** `tests/test_env_check_cb_info.py` — 4 tests, all passing.

| Case | Mocked cursor returns | `check_cb_info_freshness` outcome | Stdout contains |
|---|---|---|---|
| Empty CB_Info | `(0, None)` | `False` (FAIL) | `[FAIL] CB_Info is empty` |
| Stale CB_Info (> `CB_INFO_STALE_DAYS=7`) | `(350, now - 10 days)` | `True` (WARN, not FAIL) | `[WARN] CB_Info stale` |
| Fresh CB_Info | `(376, now - 12 h)` | `True` (OK) | `[OK]`, no `stale` |
| Query / connect raises | `pyodbc.connect.side_effect = RuntimeError` | `False` (FAIL) | `[FAIL] CB_Info query failed` |

Empty + connect-error fail closed; that's what we want before live traffic.

---

## 6. Wording standardisation (settlement)

`features/settlement/handler.py::REPLY_RELAYED` is now:

```
您的詢問已轉達結算同仁，他們會盡快與您確認，謝謝您的耐心。
```

(Was 「已轉給結算同仁…」.) `tests/test_e2e_dry_run.py` and the prior
13:30 dry-run report were updated to assert on 「已轉達」 in the success
path, and to reject **both** 「已轉達」 and 「已轉給」 in the failure path
so accidental re-introduction of the old wording would be caught.

`REPLY_RECEIVED_NOT_RELAYED` is unchanged; it deliberately uses 「無法
完成」 / 「客服同仁手動處理」 — never claims delivery.

---

## 7. CB_Info stale / empty design note

**Today's behaviour** (no change in this round):
- `scripts/env_check.py::check_cb_info_freshness`
  - **empty** → returns `False` → `env_check.py` exits non-zero. Operator
    must resolve before launch.
  - **> 7 days** → returns `True` with a `[WARN]` print. Does NOT fail
    env_check; intended as a soft signal so a stale-but-not-blocking
    state still surfaces.
  - **fresh** → returns `True` with `[OK]`.
- `features/order/handler.py` already calls `repo.find_by_code(...)`
  before any CSV write. If CB_Info is empty, the lookup returns `None`
  for every code → the handler routes through the fuzzy / no-match
  branch and never produces a CSV. Observed, not asserted (would need
  an integration test that wipes CB_Info — out of scope).

**Proposed runtime block (NOT implemented in this round; flagged for
discussion):**
- Add a startup gate inside `bot_app` lifespan that calls
  `check_cb_info_freshness()` once at boot and refuses to register the
  webhook handler if the result is `False`.
- Risk: a transient DB hiccup at boot could keep the bot down longer
  than necessary; mitigation is a small retry loop with an audit log.
- Recommendation: keep current behaviour (env_check is the gate before
  process start). Revisit only if we see live traffic with CB_Info empty
  in production.

---

## 8. Validation commands run

```text
PYTHONPATH=src python -m py_compile $(find src -name '*.py') $(find tests -name '*.py')
PYTHONPATH=src D:\miniconda3\envs\cbasenv\python.exe -m pytest -q
PYTHONPATH=src D:\miniconda3\envs\cbasenv\python.exe scripts\env_check.py
PYTHONPATH=src D:\miniconda3\envs\cbasenv\python.exe scripts\verify_db_dedupe_race.py
```

| Command | Outcome |
|---|---|
| py_compile (all `src/` + `tests/`) | clean |
| `pytest -q` | **57 passed** (was 45 before this round; +8 webhook smoke, +4 CB_Info freshness mock) |
| `env_check.py` | 6/6 OK; CB_Info 376 rows, age ≈ 1 d 19 h, fresh |
| `verify_db_dedupe_race.py` | A: PASS, B: PASS |

---

## 9. Items NOT yet validated

| Gap | Why |
|---|---|
| Live LINE platform → bot signature round-trip | not authorized in this environment; covered by hmac unit test instead |
| Live Teams Power Automate webhook | URL / endpoint owned by ops; mocked here |
| AS/400 (PSCDB) end-to-end | not in scope of this round; identity sync runs nightly under the existing scheduler |
| Concurrent OrderLog race from two web workers | implicitly covered by the unique index test; no observed failure modes warrant a parallel-process test |
| CB_Info empty live order flow | Order handler routes via `find_by_code` → no-match branch; not asserted with a live CB_Info wipe — intentionally avoided to protect operational data |
| Long-form load / soak | out of scope |

---

## 10. Files added / changed

```
A  scripts/verify_db_dedupe_race.py
A  tests/test_webhook_smoke.py
A  tests/test_env_check_cb_info.py
A  docs/reports/2026-05-06-cbas-linebot-db-integration-report.md
M  src/cbas_linebot/features/settlement/handler.py    (REPLY_RELAYED wording)
M  tests/test_e2e_dry_run.py                          (assertion + docstring wording)
M  docs/reports/2026-05-06-cbas-linebot-e2e-dry-run-report.md  (wording note)
M  docs/WORK_LOG.md                                   (new entry)
```

No `src/` logic changes other than the one wording constant. The CSV
contract, dispatch logic, dedupe SQL, and AS/400 / OpenAI integrations
are byte-identical to the 12:00 / 13:30 baseline.
