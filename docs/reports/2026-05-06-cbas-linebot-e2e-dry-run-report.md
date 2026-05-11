# CBAS LINE Bot — E2E Dry-Run Report

**Date:** 2026-05-06
**Owner:** wayne.huang
**Scope:** Validate the P0/P1 audit fixes (rounds 1 + 2) under flows that
approximate real LINE webhook traffic, without touching production CSVs,
without sending real LINE pushes, and without making outbound Teams calls.

---

## 1. Test environment

| Item | Value |
|---|---|
| Python | `D:\miniconda3\envs\cbasenv\python.exe` |
| Project root | `D:\Claude_Code\Hermes\LineBot` |
| LINE client | **mocked** — `line_client.push_text` patched to capture |
| Teams Power Automate | **mocked** — `teams_client.relay` forced success / failure |
| Live MSSQL writes | **none** — all repo functions monkey-patched in-process |
| AS/400 (PSCDB) | not exercised in this run |
| OpenAI | not exercised in test scenarios; exercised only by `env_check.py` |
| CSV output | redirected to per-test `tmp_path/csv/dry_run/` (pytest fixture) |
| Test runner | `pytest -q` (45 tests total, 14 new in `test_e2e_dry_run.py`) |
| Env check | `scripts/env_check.py` — all 6 checks OK |

No real customer LINE IDs, CUSIDs, message bodies, or production CSVs were
read or printed. No secrets are reproduced in this report.

---

## 2. Validation commands run

```text
PYTHONPATH=src python -m py_compile $(find src -name '*.py') $(find tests -name '*.py')
PYTHONPATH=src D:\miniconda3\envs\cbasenv\python.exe -m pytest -q
PYTHONPATH=src D:\miniconda3\envs\cbasenv\python.exe scripts\env_check.py
```

Result:
- Compile — clean.
- Pytest — **45 passed** (14 new E2E + 31 prior audit / smoke / format).
- env_check — **6/6 OK**:
  - CBAS_LineBot 16 tables present (LineID 2 563 rows, Quota_Asking 391, CB_Info 376).
  - CBAS (legacy) reachable.
  - OpenAI chat + embeddings respond.
  - CSV output dir writable.
  - All 7 intents wired through router.
  - **CB_Info freshness — 376 rows, last UpdateDate = 2026-05-04 17:00, age ≈ 1 day 19h** (within the 7-day staleness threshold).

---

## 3. Scenarios

All scenarios run as `pytest` cases in `tests/test_e2e_dry_run.py`. Each
test wraps the relevant boundary collaborators in fakes that capture every
side-effect call (`pushes`, `order_logs`, `relays`, `handoffs`, …) and
asserts both the *positive* outcome and the *negative* invariant (i.e.
what must NOT happen).

### A. Duplicate LINE retry — `test_A_duplicate_line_retry_zero_side_effects`

| | |
|---|---|
| Input | Same `line_message_id="m_dup_A"` delivered twice with text `買 36913 8張 122.65` |
| Expected | First delivery runs full pipeline; second delivery is short-circuited at the dedupe claim |
| Actual | Classifier ran 1×, dispatcher ran 1×, Task created 1×, Task updated 1×; **0 outbound pushes** |
| Result | **PASS** — duplicate produces zero observable side effects |

### B. Order all-in-one — `test_B_order_all_in_one_csv_then_no_customer_push` + `test_B_order_idempotent_on_replayed_message_id`

| | |
|---|---|
| Input | `IntentResult(order, code=36913, B, 8, 122.65)` |
| Expected | One CSV in `tmp_path/csv/dry_run/`, one OrderLog `generated`, NO customer push, NO overwrite |
| Actual | Exactly 1 CSV written (cp950, ends with `END`), `OrderLog.status="generated"`, **0 customer-facing pushes** containing 「已下單／已送出委託／委託成功／下單成功／已轉達／CSV」 |
| Replay test | Replaying same `line_message_id` after a prior `generated` row produces 0 new CSV files and 0 new OrderLog rows |
| Result | **PASS** |

### C. Order multi-turn slot fill — `test_C_multi_turn_slot_fill_persists_then_completes`

| | |
|---|---|
| Turn 1 | `買 36913 8張` (price=0.0) → handler asks for 價格 |
| Turn 1 expected | Task moved to `waiting_user`, StateJson stores `{order: pending_slot_fill=True, missing_fields=['價格'], quantity=8, security_code='36913'}`, **NO** CSV, **NOT** closed (ClosedAt remains NULL) |
| Turn 1 actual | Status `waiting_user` recorded, state persisted, 0 CSVs, 0 closes — match |
| Turn 2 | `122.65` routed via `continue_slot_fill` with prior state |
| Turn 2 expected | Merge yields full intent, single CSV produced, Task closed `done` |
| Turn 2 actual | 1 CSV file with `36913,B,8,122.65,…`; close `(3003, 'done')` recorded |
| Result | **PASS** |

### D. Fuzzy CB confirmation — three sub-tests

| Sub-test | Input | Expected | Actual | Result |
|---|---|---|---|---|
| `test_D_fuzzy_match_asks_first_no_premature_csv` | `買 聯華食可轉債 8張 122.65`, `find_by_code` misses, fuzzy returns 1 candidate | Bot asks the customer to confirm; NO CSV; Task NOT closed | Push contains 「聯華食36913」, 0 CSV files, 0 OrderLog rows, 0 task closes | **PASS** |
| `test_D_confirmation_yes_then_csv` | Customer replies `是` to a 1-candidate pending state | CSV finally written, task closed `done` | 1 CSV in tmp_path; close `(4005,'done')` recorded | **PASS** |
| `test_D_new_name_replaces_candidates` | Pending state has old candidate `[11111]`; customer types `統一企業可轉債` | `fuzzy_search_cb` runs again with new query; new candidate list saved; NO CSV | `fuzzy_calls == ['統一企業可轉債']`, saved candidate `99999`, original_query updated | **PASS** |

### E. FAQ approved-only — three sub-tests

| Sub-test | Input | Expected | Actual | Result |
|---|---|---|---|---|
| `test_E_faq_approved_high_score_answers` | FAQ top score 0.92 | Phrased answer pushed; `search_history` MUST raise if called | Push includes phrased answer; `history_search_calls == []` | **PASS** |
| `test_E_faq_low_score_handsoff_no_history_fallback` | FAQ top score 0.31 (below 0.75 threshold) | HANDOFF_TEXT pushed; HandoffLog written; **no history fallback** | Handoff text 「客服／專人」 pushed; HandoffLog reason contains `low confidence`; `history_search_calls == []` | **PASS** |
| `test_E_faq_handler_does_not_import_search_history` | Static module check | `cbas_linebot.features.faq.handler` must NOT bind `search_history` | Attribute absent | **PASS** |

### F. Settlement Teams success / failure — two sub-tests

| Sub-test | `relay()` mock | Expected | Actual | Result |
|---|---|---|---|---|
| `test_F_settlement_teams_success_pushes_relayed` | `(True,'ok')` | `mark_sent` called; push contains 「已轉達」; no handoff | `relay_marks=[(1,'sent','ok')]`; push 「您的詢問已轉達結算同仁…」; `handoffs==[]`; close `(6006,'handoff')` | **PASS** |
| `test_F_settlement_teams_failure_does_not_claim_relayed` | `(False,'no_url_configured')` | `mark_failed` called; push DOES NOT contain 「已轉達／已轉給」; HandoffLog written | `relay_marks=[(1,'failed','no_url_configured')]`; push contains 「無法完成」; HandoffLog recorded; close `(6007,'handoff')` | **PASS** |

### G. CB_Info freshness guard — two sub-tests

| Sub-test | Expected | Actual | Result |
|---|---|---|---|
| `test_G_env_check_has_cb_info_freshness_function` | `scripts/env_check.py` exposes `check_cb_info_freshness` and `CB_INFO_STALE_DAYS ≥ 1` | Both present; threshold = 7 days | **PASS** |
| `test_G_order_handler_consults_cb_repo_before_csv` | Order handler calls `repo.find_by_code` before `_atomic_write_with_collision_retry` | Source-order check satisfied | **PASS** |

Live observation from `env_check`:
- CB_Info rows = **376**
- last UpdateDate = **2026-05-04 17:00**
- age = **1 day 19 h** → well within the 7-day staleness window
- Order flow can safely validate codes against CB_Info today.

---

## 4. Test markers / written artifacts

| Boundary | What was written | Identifier |
|---|---|---|
| MSSQL (any DB) | **nothing** — all repo functions in-memory faked | n/a |
| AS/400 (PSCDB) | **nothing** | n/a |
| LINE Push API | **nothing** — `line_client.push_text` patched | mock list `FakeStore.pushes` |
| Teams Power Automate | **nothing** — `teams_client.relay` patched | mock list `FakeStore.relays` |
| CSV files | per-test `tmp_path/csv/dry_run/E_DRYRUN_<tail>.csv` | pytest auto-cleans `tmp_path` after each test |
| Test customer marker | `cusid="E_DRYRUN"`, `cusname="DRY_RUN_TEST"`, `line_id` prefix `U_DRY_*`, `line_message_id` prefix `m_*`, task IDs in 1000–9999 range | unique enough to identify any accidental escape |

No production CSV directory was written. No real customer rows were
inserted, updated, or deleted.

---

## 5. Failures and follow-ups

**Zero hard failures.** One wording hiccup, since standardised:
- The success-path Teams reply was originally 「已轉給結算同仁…」 in code
  but documented as 「已轉達」. After this round (see WORK_LOG 14:30 entry),
  `REPLY_RELAYED` in `features/settlement/handler.py` is now
  「您的詢問已轉達結算同仁，他們會盡快與您確認，謝謝您的耐心。」 — all
  tests, audits, and reports use that single phrase.

### Suggested follow-ups (not in this report's scope)

1. **DB-backed dedupe integration test** — currently the filtered unique
   index on `MessageLog(LineMessageID) WHERE Role='user'` is exercised
   only via mocks. Recommend a one-off integration script that opens two
   real connections and races identical inserts. Already noted in
   `docs/WORK_LOG.md` 12:00 entry.
2. **CB_Info refresh job alarm** — env_check WARNs at >7 days. Wire that
   into the admin dashboard so freshness is visible without running
   env_check manually.
3. **Settlement relay queue** — on Teams failure today we record a
   HandoffLog and stop. Could optionally enqueue for retry, but only
   when the customer-facing reply continues to honor the "do not claim
   delivered" rule.

---

## 6. Invariants validated by this run

| Invariant | How it was tested |
|---|---|
| Duplicate webhook produces no `_resolve_customer`, no Task creation, no classifier call, no dispatch, no push, no second CSV | A |
| Successful order CSV write is **never** accompanied by a customer-facing push of 「已下單／已送出委託／委託成功／下單成功／CSV」 | B |
| Replayed `line_message_id` at the order layer does not produce a second CSV | B |
| Multi-turn slot fill keeps the Task in `waiting_user` (ClosedAt NULL) until all slots are present, and only then writes one CSV | C |
| Fuzzy CB lookup never auto-picks a candidate; CSV is gated on confirmation | D |
| Customer reply with a different name re-runs `fuzzy_search_cb` instead of treating it as cancellation | D |
| FAQ handler **never** calls `search_history`; low-confidence answers go to HandoffLog | E |
| Teams success → 「已轉達」 push + `mark_sent`; Teams failure → softer reply + `mark_failed` + HandoffLog, never claims delivered | F |
| `env_check.py` enforces CB_Info freshness; live CB_Info today is fresh (1 d 19 h, < 7-day threshold) | G |

---

## 7. Bottom line

The current code base honours every P0/P1 invariant under the simulated
flows. The mocks chosen (LINE, Teams, all repos) correspond to the
exact integration boundaries where production traffic would otherwise
escape the test harness, so a green run here is meaningful evidence
that:

- Duplicates cannot mis-fire admin notifications or stray Task rows.
- The CSV path stays single-write, never-overwrite, never-side-channel.
- Customer-facing replies remain truthful (especially for Teams relay).
- Approved-knowledge boundary on FAQ replies is enforced both at runtime
  and structurally (no module-level binding of `search_history`).

No code in `src/` was modified by this report — only the test suite and
documentation grew.
