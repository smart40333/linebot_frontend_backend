# CBAS LineBot Cleanup / Refactor Audit — Owner Decision Sheet

Generated: 2026-05-21 14:32
Project: `D:\Claude_Code\Hermes\LineBot`
Mode: read-only audit summary for Wayne review

目的：
這份文件整理目前 CBAS LineBot 專案在多次修改後，可能需要清理、重構、刪除或保留的項目。
每一項都保留 `Wayne suggestion / decision` 區塊，讓 Wayne 可以直接填寫要怎麼處理；之後 Hermes 會依照這份 decision sheet 執行，不自行猜測。

安全邊界：
- 本次 audit 沒有刪檔。
- 沒有改專案 code。
- 沒有 DB write。
- 沒有重啟服務。
- 沒有 LINE push。
- 沒有 Teams / Power Automate POST。
- 沒有產生 order CSV。

驗證狀態：
- `pytest --collect-only -q`: 207 tests collected
- `pytest -q`: 207 passed
- runtime: `D:\miniconda3\envs\cbasenv\python.exe`

---

## Decision Legend

建議 Wayne 在每一項填：

- `DO_FIX`: 要修邏輯 / refactor
- `SAFE_DELETE`: 可直接刪
- `ARCHIVE`: 移到 archive，不直接刪
- `KEEP`: 保留
- `IGNORE_NOW`: 先不處理
- `NEED_MORE_CHECK`: 需要再查證
- `CUSTOM`: Wayne 自訂處理方式

每一項下面都有：

```text
Wayne suggestion / decision:
- Decision:
- Notes:
- Priority:
```

---

# A. P0 / High-risk Logic Issues

## A1. `/internal/notify/unbound` 被誤用成 remove，但實際是 touch/add

Priority: P0
Category: logic bug / endpoint semantics
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/identity/intake.py`
- `src/cbas_linebot/integrations/admin_client.py`
- `src/cbas_linebot/api/admin_app.py`

### Finding

`identity/intake.py` 裡有註解表示要讓 dashboard drop/remove 這個 LineID。
但實際呼叫的是：

```text
/internal/notify/unbound
```

而 `admin_app.py` 的 `notify_unbound()` 實際行為是：

```python
unbound_ring.touch(req.line_id, req.display_name)
```

也就是加入/更新未綁定清單，不是移除。

### Risk

- 已綁定或剛綁定成功的 LINE ID 可能又被放回 Admin 未綁定清單。
- 這看起來像後續 patch 時，把舊 endpoint 拿來做相反語意。

### Proposed handling

不要刪 code，應該修邏輯：

- 新增明確 endpoint，例如 `/internal/notify/unbound/drop`
- 或讓 payload 支援 `action="remove"`
- 原本 `/internal/notify/unbound` 只保留通知未綁定用途

### Wayne suggestion / decision

```text
Decision: DO_FIX
Notes: 語意要修改清楚
Priority: P1
```

---

## A2. Order CSV 寫入失敗時，註解說要 push 客戶，但實際不 push

Priority: P0
Category: logic contradiction / customer notification policy
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/order/handler.py`

### Finding

`_push_and_log()` 名字像會 push，但實際只寫：

- `MessageLog`
- `Task.last_bot_text`

不推 LINE。

CSV write failed 分支附近註解表示：

```text
Only push when something went wrong
```

但實際仍呼叫 `_push_and_log()`，所以客戶不會收到錯誤通知。

### Risk

若客戶確認下單後 CSV 寫入失敗，系統可能只在後台記錄，客戶端靜默。

### Decision needed

Wayne 需要決定：

Option A:
CSV fail 也 admin-only，不推客戶。

Option B:
CSV fail 要推客戶錯誤通知。

### Proposed handling

無論選哪個，都應該：

- 改掉 misleading 註解
- 拆成兩個語意明確的函式：
  - `_log_order_response_only()`
  - `_push_customer_and_log()`

### Wayne suggestion / decision

```text
Decision: Do fix, Option A
Notes: 我們現在還在測試，所以不需要推給客戶，而且也有另一套推給客戶的系統。我們只需要安穩的產出正確的csv，然後留有log可以讓Admin 跟 AI看就好了
Priority: P0
```

---

## A3. 133008 monitor 在 Bot scheduler 裡跑，但 email 依賴 Windows Outlook COM

Priority: P0 / P1
Category: runtime mismatch / duplicated external notification risk
Suggested action: DO_FIX / NEED_MORE_CHECK

### Related files

- `src/cbas_linebot/api/bot_app.py`
- `src/cbas_linebot/features/monitors/scheduler.py`
- `src/cbas_linebot/features/monitors/repo.py`

### Finding

Bot app lifespan 會啟動 `monitor_scheduler`。
133008 scheduler 會跑正式 notify。
133008 email sender 使用：

```python
win32com.client.Dispatch("Outlook.Application")
```

這在 WSL / 非 Windows Outlook runtime 下可能失敗。

另外，如果 Teams 先送成功、email 後失敗，整批 notification 可能被標 failed，下一輪可能重送 Teams/email。

### Risk

- Teams 重複通知
- email 重複寄送
- WSL / Windows runtime 行為不一致
- per-channel 成功/失敗狀態不清楚

### Proposed handling

- 133008 email 發送改為 Windows host job/service 或明確 bridge。
- notification log 拆 per-channel 狀態：
  - `teams_success`
  - `email_success`
- Teams 成功 email 失敗時，下次只補 email，不要重送 Teams。

### Wayne suggestion / decision

```text
Decision: Do fix
Notes: 照你建議修改
Priority: P1
```

---

# B. P1 Logic / Architecture Refactor Candidates

## B1. 14:00 order pending cleanup 掛在 Admin scheduler，不在 Bot scheduler

Priority: P1
Category: scheduler lifecycle / stale order state
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/identity/scheduler.py`
- `src/cbas_linebot/api/admin_app.py`
- `src/cbas_linebot/api/bot_app.py`
- `src/cbas_linebot/storage/repos/task.py`

### Finding

Daily 14:00 cleanup 已存在，但掛在 identity/admin scheduler。
Admin 沒開或啟動失敗時，Bot 仍可能繼續處理 webhook，但 stale order pending 不會被清掉。

### Risk

隔天舊 `pending_slot_fill` / `pending_confirmation` 可能攔截新下單訊息。

### Proposed handling

- 把 order pending cleanup 移到 Bot 也會啟動的 scheduler。
- 或獨立為 shared scheduler module。
- Bot health endpoint 顯示 order cleanup job 狀態。

### Wayne suggestion / decision

```text
Decision: do fix
Notes: 
Priority: P0
```

---

## B2. FAQ / 非推送回覆用 `role="assistant"` 寫入 MessageLog，可能污染 learning

Priority: P1
Category: learning data pollution / push gating
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/faq/handler.py`
- `src/cbas_linebot/features/faq/admin.py`

### Finding

FAQ handler 現在不推 LINE，只寫 MessageLog。
但寫入 `role="assistant"`。
FAQ learning 會讀 user + assistant，可能把「其實沒有推給客戶的 would-have reply」當成真實客服回答。

### Risk

FAQ learning / review candidate 可能學到沒有真的發生的客服回答。

### Proposed handling

Silent/internal reply 不要跟真實 assistant outbound 混在一起。

可選：

- 改 `role="system"`
- 或 message metadata 增加 `pushed_to_line=false`
- FAQ learning 只吃實際推送或人工客服真實回覆

### Wayne suggestion / decision

```text
Decision: do fix
Notes: 要確實分開，但你不是說沒辦法紀錄人工客服真實回覆嗎? 這點待會跟我確認。這個是最重要的部分，現在LLM的認知能力，RAG分類能力明顯很弱。你可以開一個專案專門處理LLM回覆。之後再與主專案CBAS Line Bot銜接
Priority: P0
```

---

## B3. Identity pending 同樣姓名/email 重送時，可能反覆 delete/insert pending 並重複通知 Admin

Priority: P1
Category: duplicate pending state / admin noise
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/identity/intake.py`

### Finding

目前有處理「pending 存在但新資料不同」時要確認 replacement。
但如果 pending 存在且 name/email 完全相同，沒有短路。
可能繼續：

- `pending_delete`
- `pending_insert`
- `notify_pending`

### Risk

- PendingID 一直更新
- Admin pending feed 重複出現
- 使用者只是重送相同資料，系統卻像新事件一樣處理

### Proposed handling

Same pending name/email 直接短路：

- 不 delete/insert
- 不 notify_pending
- 可只回「已收到，正在核對」或只更新 task summary

### Wayne suggestion / decision

```text
Decision: do_fix
Notes: 照你建議修改
Priority: p0
```

---

# C. P2 Refactor Candidates

## C1. Identity incomplete flow 有兩套邏輯，容易分歧

Priority: P2
Category: duplicate logic
Suggested action: DO_FIX / REFACTOR

### Related files

- `src/cbas_linebot/features/identity/intake.py`
- `src/cbas_linebot/features/identity/handler.py`

### Finding

`maybe_handle_identity()` 有 name-only/email-only 邏輯。
`identity/handler.py` 也有 name-only/email-only 邏輯。
兩邊都有安全檢查，但細節不完全一致。

### Proposed handling

- incomplete identity 只留 intake 一套。
- generic identity handler 只處理 complete name+email 或委派 intake 共用函式。

### Wayne suggestion / decision

```text
Decision: do_fix and refactor
Notes: 現在綁定的邏輯非常混亂，而且常常會判斷錯誤，且太複雜不好維護，我們改成簡單的版本。我們現在對於身份判斷只有出現在客戶訊息有明顯出現"email"的內容的時候，再去檢查訊息中是否有名字，並判斷訊息內容，如果是身份驗證內容才真正綁定。客戶有可能會以條列式回答，例如:
1. 姓名
2. email
3. 簡答(是或是否或是Y or N)
4. 簡答(是或是否或是Y or N)
因為他們一進到官方Line，會有greeting訊息要他傳他的姓名+eamil以及兩三個問題。所以格式會像這樣。Besides, 之前LLM常常看到客戶打 exactly "email"這個單字，就判斷成是帳號綁定內容。這是完全錯誤的，這點也需要好好改進

Priority: P0
```

---

## C2. Identity pending follow-up 可能把「新姓名 + email」錯合併到舊 pending name

Priority: P2
Category: identity state merge edge case
Suggested action: DO_FIX

### Related files

- `src/cbas_linebot/features/identity/intake.py`

### Finding

例如 state 是 `pending_email_for_name`，下一句只抓 email，沿用舊 name。
如果客戶下一句其實重送完整：

```text
李四 lee@example.com
```

系統可能用舊 name + 新 email 合併。

### Proposed handling

Pending follow-up 時先嘗試解析 complete name+email。
如果完整 pair 與舊 pending 不同，走 replacement confirmation。

### Wayne suggestion / decision

```text
Decision: Do fix
Notes: 根據上一點，一起判斷該怎麼修改
Priority: P0
```

---

## C3. TaskType 長期是 unknown，後台/cleanup/filter 會不準

Priority: P2
Category: task state hygiene
Suggested action: DO_FIX / REFACTOR

### Related files

- `src/cbas_linebot/agent/orchestrator.py`
- `src/cbas_linebot/storage/repos/task.py`
- order / identity / faq handlers

### Finding

Active task 建立時 `task_type="unknown"`。
後續 handler 多數只更新 summary/status/state，不更新 TaskType。

### Risk

Admin 後台依功能分類時，可能看到大量 unknown。
Cleanup/filter 若未來依 TaskType，會不準。

### Proposed handling

- `task_repo.update` 支援 task_type。
- handler 開頭或 dispatch 後更新成：
  - `order`
  - `identity`
  - `faq`
  - `quota`
  - `settlement`
- cleanup 可同時用 TaskType + StateJson 判斷。

### Wayne suggestion / decision

```text
Decision: do fix
Notes: 
Priority: P2
```

---

## C4. `_push` / `_push_and_log` 命名誤導

Priority: P2
Category: naming / side-effect clarity
Suggested action: REFACTOR

### Related files

- `src/cbas_linebot/features/order/handler.py`
- `src/cbas_linebot/features/faq/handler.py`

### Finding

函式名叫 push，但實際不 push LINE。
對金融/客服系統很危險，維護者會誤判客戶是否收到訊息。

### Proposed handling

Rename to clearer names:

- `_record_internal_reply()`
- `_log_without_customer_push()`
- `_push_customer_and_log()`

### Wayne suggestion / decision

```text
Decision: refactor
Notes:
Priority: P2
```

---

# D. Safe-delete Candidates

這些是 cache / 本機暫存 / editor 檔。
建議仍先由 Wayne 勾選確認。

## D1. Python cache / pyc

Priority: cleanup-safe
Category: generated cache
Suggested action: SAFE_DELETE

### Paths / patterns

- `**/__pycache__/`
- `*.pyc`

### Finding

`.gitignore` 已忽略 `__pycache__` 和 `*.py[cod]`。
掃到約 240 個 `.pyc`。

### Proposed dry-run

```bash
git -C /mnt/d/Claude_Code/Hermes/LineBot clean -ndX -- '**/__pycache__/' '*.pyc'
```

### Proposed delete after confirmation

```bash
git -C /mnt/d/Claude_Code/Hermes/LineBot clean -fdX -- '**/__pycache__/' '*.pyc'
```

### Wayne suggestion / decision

```text
Decision: safe delete
Notes:
Priority: p2
```

---

## D2. `tunnel_url.txt`

Priority: cleanup-safe
Category: local tunnel/cache artifact
Suggested action: SAFE_DELETE if not currently used

### Path

- `tunnel_url.txt`

### Finding

`.gitignore` 已標成 local tunnel/cache artifact。

### Proposed handling

如果不是現在正式 tunnel 使用中，可刪。

### Wayne suggestion / decision

```text
Decision: safe delete
Notes: 確認一下是否為暫存的那種網址，是的話就delete
Priority: P2
```

---

## D3. `tmp_check_cbas_ports.ps1`

Priority: cleanup-safe
Category: one-off diagnostic script
Suggested action: SAFE_DELETE

### Path

- `tmp_check_cbas_ports.ps1`

### Finding

- untracked
- `tmp_*` 命名
- 只是一個查 8000/8002 port 的一次性診斷 script
- repo 內沒有引用

### Wayne suggestion / decision

```text
Decision: safe delete
Notes:
Priority: P2
```

---

## D4. `LineBot.code-workspace`

Priority: cleanup-safe
Category: local editor workspace
Suggested action: SAFE_DELETE or gitignore

### Path

- `LineBot.code-workspace`

### Finding

VS Code workspace local file，untracked。

### Proposed handling

如果不打算分享 workspace 設定，可刪或加入 `.gitignore`。

### Wayne suggestion / decision

```text
Decision:gitignore
Notes: 這個我要用vscode開啟用的
Priority:
```

---

# E. Review-delete Candidates

這些不建議直接刪，需 Wayne 決定。

## E1. Power Automate / PAM 截圖 PNG

Priority: cleanup-review
Category: screenshot / debugging artifact
Suggested action: REVIEW_DELETE / ARCHIVE

### Paths

- `pam2.png`
- `powerautomate.png`
- `powerautomate_fail.png`
- `powerautomate_fail_105070.png`
- `powerautomate_fail_133008.png`
- `powerautomate_fail_condition.png`
- `powerautomate_fail_switch.png`

### Finding

- untracked
- 像是除錯截圖
- 不是 runtime 必要檔

### Proposed handling

- 若已寫進文件或不需要留證據，可刪。
- 若要保留，建議移到 `docs/assets/` 或 archive，不要散在 repo root。

### Wayne suggestion / decision

```text
Decision: delete
Notes:
Priority: P2
```

---

## E2. `tools/_debug_133008.py`

Priority: cleanup-review
Category: one-off DB diagnostic script
Suggested action: REVIEW_DELETE / ARCHIVE / formalize

### Path

- `tools/_debug_133008.py`

### Finding

- untracked
- one-off diagnostic script
- 會讀 production DB
- 不適合留在一般 `tools/` 讓人誤執行

### Proposed handling

如果只是一次性查 133008，可刪。
如果要保留，改成正式 read-only monitoring command 並加安全說明。

### Wayne suggestion / decision

```text
Decision: delete
Notes:
Priority: p2
```

---

## E3. Teams / Power Automate manual test scripts

Priority: cleanup-review
Category: external side-effect manual scripts
Suggested action: REVIEW_DELETE / ARCHIVE / rename dangerous manual tools

### Paths

- `tools/_test_105070_teams.py`
- `tools/_test_133008_teams.py`

### Finding

- untracked
- 名稱像會測 Teams / Power Automate
- 可能有外部副作用

### Proposed handling

如果測試已完成，可刪。
若保留，應改名成 `manual_send_test_*.py` 並放進明確 manual tools 資料夾，避免誤執行。

### Wayne suggestion / decision

```text
Decision: delete
Notes:
Priority:p2
```

---

## E4. `docs/backups/admin_quota_ui_20260508_121050/`

Priority: cleanup-review
Category: source backup / rollback artifact
Suggested action: REVIEW_DELETE / ARCHIVE

### Path

- `docs/backups/admin_quota_ui_20260508_121050/`

### Finding

- rollback backup
- 其中 `repo.py` 與正式 `src/cbas_linebot/features/quota/repo.py` 完全相同
- 長期放 source backup 會污染 code search / review

### Proposed handling

如果 rollback 已不需要，可刪或移到 repo 外封存。

### Wayne suggestion / decision

```text
Decision: delete
Notes:
Priority:p2
```

---

## E5. Owner edit backup files

Priority: cleanup-review
Category: review backup artifact
Suggested action: REVIEW_DELETE / ARCHIVE

### Paths

- `docs/reviews/history_qa_candidates_docx_answered_for_review.md.bak_before_owner_edit_field`
- `docs/reviews/history_qa_candidates_docx_answered_for_review.csv.bak_before_owner_edit_field`

### Finding

- backup suffix
- 可能是人工審查前備份

### Proposed handling

如果 owner edit 已完成且不需追溯，可刪。
若含重要人工審查歷史，移到 archive。

### Wayne suggestion / decision

```text
Decision: keep，不動作
Notes:
Priority:
```

---

## E6. Early manual test scripts under `scripts/`

Priority: cleanup-review
Category: old manual scripts
Suggested action: REVIEW_DELETE / ARCHIVE

### Paths

- `scripts/test_search.py`
- `scripts/test_search_history_only.py`
- `scripts/test_auto_bind.py`
- `scripts/dry_run_agent.py`

### Finding

- 看起來是早期手動測試腳本
- 正式測試應該已轉到 `tests/`
- repo 內沒有明確引用

### Proposed handling

確認沒人在手動用後可刪。
或移到 `docs/archive/manual_scripts/`。

### Wayne suggestion / decision

```text
Decision: delete
Notes:
Priority:
```

---

## E7. RAG rebuild chat FAQ candidates

Priority: cleanup-review
Category: review artifact / possible business value
Suggested action: REVIEW_DELETE / ARCHIVE / KEEP until reviewed

### Paths

- `docs/reviews/rag_rebuild_chat_faq_candidates.csv`
- `docs/reviews/rag_rebuild_chat_faq_candidates.md`

### Finding

- untracked
- 是 RAG/FAQ rebuild candidate artifact
- 可能有 review/business value

### Proposed handling

不要直接刪。
先確認是否已審核/匯入。
若已完成，移 archive 或刪。

### Wayne suggestion / decision

```text
Decision: keep
Notes:
Priority:
```

---

# F. Do-not-delete / Keep for Now

## F1. `tools/monitoring/linebot_readonly_monitor.py` and monitoring tools

Priority: keep
Category: production read-only monitoring
Suggested action: KEEP

### Paths

- `tools/monitoring/linebot_readonly_monitor.py`
- `tools/monitoring/*`

### Finding

看起來是正式 read-only production monitoring 工具。
`docs/monitoring` 有提到 maintenance / cron 用途。

### Wayne suggestion / decision

```text
Decision: keep
Notes:
Priority:
```

---

## F2. `docs/monitoring/`

Priority: keep
Category: monitoring handoff / safety docs
Suggested action: KEEP

### Finding

包含 maintenance / Power Automate / monitoring handoff / checklist。
是營運交接與安全邊界文件。

### Wayne suggestion / decision

```text
Decision: keep
Notes:
Priority:
```

---

## F3. Runbooks and business reference docs

Priority: keep
Category: runbook / business reference
Suggested action: KEEP

### Paths

- `docs/runbooks/CBAS_LineBot_Startup_Runbook.md`
- `docs/CBAS_LineBot_Formal_UAT_Preflight.md`
- `docs/WORK_LOG.md`
- `docs/cmoney_cb_info_sync.md`

### Wayne suggestion / decision

```text
Decision: keep
Notes:
Priority:
```

---

## F4. `learning_material/chats/`

Priority: keep / handle carefully
Category: raw chat exports / possible PII / learning source
Suggested action: KEEP unless archived safely

### Finding

可能含 PII / raw chat exports。
是 FAQ learning / history mining source。
`.gitignore` 已特別標註。

### Proposed handling

- 不提交。
- 不亂刪。
- 若要清，先備份到安全位置，由 Wayne 決定。

### Wayne suggestion / decision

```text
Decision: keep
Notes:
Priority:
```

---

## F5. New regression tests

Priority: keep
Category: regression coverage
Suggested action: KEEP

### Examples

- `tests/test_identity_incomplete_binding.py`
- `tests/test_identity_pending_change_message.py`
- `tests/test_monitor_105070_no_empty_teams_send.py`
- `tests/test_monitor_133008_email.py`
- `tests/test_order_state_machine_regressions.py`
- `tests/test_order_star_format.py`

### Finding

雖然很多是 untracked，但它們對應近期 bug fix regression。
`pytest` 已收集並全數通過。

### Wayne suggestion / decision

```text
Decision:如果是測試用的，archive
Notes:
Priority:
```

---

# G. Test Cleanup / Validation Improvements

## G1. `tests/test_e2e_dry_run.py` scenario 名稱/註解過時

Priority: low / cleanup
Category: obsolete test naming / comments
Suggested action: UPDATE_TEST_DOCS

### Finding

註解還寫 all-in-one order 會 CSV produced。
但現在正確流程是先 final confirmation，yes 後才 CSV。
測試行為是對的，名稱/註解過時。

### Proposed handling

更新 test name / docstring，不改行為。

### Wayne suggestion / decision

```text
Decision: update
Notes:
Priority: p2
```

---

## G2. `tests/test_identity_pending_change_message.py` full-string exact assert 太脆

Priority: low / cleanup
Category: brittle test
Suggested action: UPDATE_TEST_ASSERTS

### Finding

完整比對中文文案。
標點/換行微調就 fail。

### Proposed handling

改成檢查必要語意與禁止語句：

Must contain:

- `原提供比對`
- `新提供比對`
- 是否使用新 email 的確認語意

Must not contain:

- `姓名：`
- `您先前已有一筆待驗證資料`

若 Wayne 希望文案完全 frozen，才保留 full snapshot。

### Wayne suggestion / decision

```text
Decision: update
Notes: 參照此文件前幾項我要你改的LLM判別的內容，改完再來看這個怎麼改
Priority:
```

---

## G3. Order fresh-message override 測試缺同檔完整重送與 orchestrator path

Priority: medium / test gap
Category: regression coverage gap
Suggested action: ADD_TESTS

### Finding

已測：

- 舊 pending 被不同 code/name 的新 order 覆蓋
- 改價取最後價格

缺：

- 同一檔但完整重送新張數/新價格
- orchestrator active_task_state 端到端路徑
- supersede 後 `line_message_id` / `source_line_message_id` 是否正確

### Wayne suggestion / decision

```text
Decision: add_test
Notes: 測試完將不需要的測試檔刪掉
Priority:
```

---

## G4. 14:00 cleanup 缺 scheduler registration test

Priority: medium / test gap
Category: scheduler coverage
Suggested action: ADD_TESTS

### Finding

已測：

- cleanup SQL target
- cleanup broadcast count

缺：

- `start()` 是否真的註冊 `CronTrigger hour=14 minute=0 Asia/Taipei`
- health / `next_run_times()` 是否包含 `order_pending_cleanup_daily`

### Wayne suggestion / decision

```text
Decision: add_test
Notes: 測試完將不需要的測試檔刪掉
Priority:
```

---

## G5. 133008 no-new rows guard 測試不足

Priority: medium / test gap
Category: monitor empty-send guard
Suggested action: ADD_TESTS

### Finding

105070 empty-send guard 測得很好。
133008 有 email/Teams 順序測試，但缺：

- detect_133008 空資料時，不產生附件
- 不寄 Outlook
- 不發 Teams

### Wayne suggestion / decision

```text
Decision: ADD_TESTS
Notes:
Priority:
```

---

# H. Suggested Work Batches

## Batch A. Pure safe cleanup

Suggested action: SAFE_DELETE only after Wayne approval

Items:

- D1 Python cache / pyc
- D2 `tunnel_url.txt`
- D3 `tmp_check_cbas_ports.ps1`
- D4 `LineBot.code-workspace`

### Wayne suggestion / decision

```text
Decision:D4不刪，其他刪
Notes:
Priority:
```

---

## Batch B. P0 / P1 logic fixes

Suggested action: DO_FIX

Items:

- A1 unbound endpoint semantics
- A2 order CSV write failed push/log policy
- A3 133008 runtime + per-channel notification status
- B1 order pending cleanup scheduler lifecycle
- B2 silent assistant logs polluting FAQ learning
- B3 same pending identity short-circuit

### Wayne suggestion / decision

```text
Decision: DO_FIX
Notes:
Priority:
```

---

## Batch C. Repo hygiene / review-delete cleanup

Suggested action: REVIEW_DELETE / ARCHIVE

Items:

- E1 root PNG screenshots
- E2 `tools/_debug_133008.py`
- E3 Teams / Power Automate manual test scripts
- E4 docs backup source folder
- E5 owner edit backup files
- E6 early manual scripts
- E7 RAG rebuild chat FAQ candidates

### Wayne suggestion / decision

```text
Decision: 這跟之前的重複阿 我都給過各別意見了
Notes:
Priority:
```

---

## Batch D. Test cleanup and coverage

Suggested action: UPDATE_TESTS / ADD_TESTS

Items:

- G1 update obsolete e2e test names/docstrings
- G2 reduce brittle identity replacement wording assert
- G3 add order fresh-message override gaps
- G4 add 14:00 cleanup scheduler registration tests
- G5 add 133008 empty-send guard tests

### Wayne suggestion / decision

```text
Decision: 這跟之前的重複阿 我都給過各別意見了
Notes:
Priority:
```

---

# Owner Free-form Notes

Wayne 可以在這裡寫整體策略、優先順序或刪除原則。

```text
Overall suggestion / decision:


Must keep:


Must delete: 所有測試檔跟測試檔產出的內容都不需要了，我要乾淨的環境


Need more audit: LLN RAG 語意判別模型是非常大的問題，要仔細review。要能正確的依上下文分辨出 A. 是否為下單 B. 是否為身份驗證 C. 是否為詢問交割內容 D. 是否為疑難雜症


Execution order:


Other notes:

```
