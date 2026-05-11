# 功能狀態總覽

統一查詢板。每次完成或新增 TODO 都更新這份。
詳細進度請看 [STATUS.md](STATUS.md)；架構圖見 [01_六泳道流程圖_v2.svg](architecture/01_六泳道流程圖_v2.svg)。

---

## 圖例

- ✅ DONE — 已實作 + 驗過
- 🟡 WIP — 寫了一半 / 有 stub / 待測
- ⛔ TODO — 還沒動
- 🔵 EXTERNAL — 由外部既有 script 處理

---

## 流程圖節點對應

| 節點 | 模組 | 狀態 | 主要檔案 |
|---|---|---|---|
| 客戶 LINE 訊息進來 | `api/bot_app.py` | ✅ | LINE webhook + signature |
| 第 2 道 訊息分類器 | `intents/classifier.py` | ✅ | gpt-4o-mini, JSON-only |
| 路由派發 | `intents/router.py` | ✅ | intent → handler dispatch |
| **A. 下單** | `features/order/handler.py` | ✅ | 寫 CSV + OrderLog + push |
| A-1-1-1. 後台完成下單 → push 客戶 | `features/order/admin.py` | ⛔ | mark-complete endpoint TODO |
| **A-2. 額度不足 / 105070** | `features/order_rejection/` | 🔵 | `PSC_Competition/105070/cbas_monitor_105070.py` |
| A-2-2-1. 結算部處理完成 → push 客戶 | `features/order_rejection/callback.py` | ⛔ | callback endpoint TODO |
| **B. 詢問額度** | `features/quota/handler.py` | ✅ | INSERT Quota_Asking + push |
| B-1-1. AI 輔助分類（風險/急迫度）| `features/quota/` | ⛔ | LLM 二次分類 TODO |
| B-1-1-1. 業務 Approve/Not | `features/quota/admin.py` | ⛔ | approve/reject 端點 + push |
| **C. 開戶 / 身分綁定** | `features/identity/` | ✅ | classifier 抽 (name, email) → intake 純 Python |
| C-1-3. 未綁定 → 比對 AS400 | `features/identity/sync.py` | ✅ | DSN=PSCDB, FSPCS0M WHERE CBASCODE='Y' |
| C-1-3-1. 身分相同 → 綁定 | `features/identity/intake._verify_and_bind_or_queue` | ✅ | bind + push 綁定成功訊息 |
| C-1-3-2. 比對不到 → 暫存客戶 | `features/identity/repo.py` | ✅ | Pending_Identify 表 + push 待驗證訊息 |
| C-1-3-2-1. 每日 17:00 自動經辦 | `features/identity/scheduler.py` | ✅ | APScheduler Asia/Taipei cron 17:00 |
| AS400 連線 | `storage/db_as400.py` | ✅ | DSN=PSCDB, FSP631 |
| Admin: 手動觸發同步 | `POST /api/identity/sync-now` | ✅ | dashboard ⇅ 按鈕 |
| Admin: 排程狀態 | `GET /api/identity/sync-status` | ✅ | next_run + scheduler_running |
| Admin: 未綁定客戶即時清單（WS）| `api/dashboard_state.py` + `admin.py` | ✅ | in-memory ring + WS broadcast |
| Admin: 客戶搜尋 / 綁定 / 解綁 | `features/identity/admin.py` | ✅ | manual /bind 也會 push 綁定成功 |
| Admin: Pending_Identify 列表 / 比對 / 刪除 | `features/identity/admin.py` | ✅ | match-all 自動 push 給每個成功綁定的人 |
| Admin: 推播偏好（AuctionNofi / IPO_Info / ready_to_pay）| `features/identity/admin.py` | ✅ | `/api/identity/push-prefs` |
| Admin: **中控 Dashboard HTML**（CBAS Console）| `api/templates/dashboard.html` | ✅ | Fraunces+IBM Plex+JetBrains Mono；3 欄；WebSocket |
| **D. 其他問題 / FAQ** | `features/faq/handler.py` | ✅ | search_faq → 高分用 LLM 改寫；低分→handoff |
| **D. 系統操作問題** | 共用 faq handler | ✅ | 同上 |
| D-1-1-1. 回覆轉接人工 | `features/faq/handler.py` | ✅ | 內含低分 handoff |
| Admin: KnowledgeDraft 審核 | `features/faq/admin.py` | ⛔ | 流程未做 |
| **E. 委託/成交查詢** | `features/trade_lookup/` | 🔵 SKIP | 既有外部 script，待整合 |
| **交割款（settlement）** | `features/settlement/handler.py` | ✅ | SettlementRelay + Teams 轉送 + push |
| 結算部回應 → push 客戶 | `features/settlement/callback.py` | ⛔ | callback endpoint TODO |
| Admin: relays 列表 / 狀態 | `features/settlement/admin.py` | ✅ | `/api/relays` |
| **第 6 道 LINE 自動回覆** | 各 handler 自己 push | ✅ | 每個 handler 結束前 push 並寫 MessageLog |
| **學習迴路** | `features/learning/` | 🟡 | ingest ✅；miner / qa_generator ⛔ |
| **unclear / 看不懂** | `features/unclear/handler.py` | ✅ | push 澄清提示 |

---

## 共用基礎建設

| 項目 | 狀態 | 備註 |
|---|---|---|
| LINE webhook + signature 驗證 | ✅ | `integrations/line_client.py` |
| LINE Profile API（取得 displayName） | ✅ | 用於 dashboard 顯示真實名稱 |
| 訊息分類器（單次 LLM call） | ✅ | `intents/classifier.py`，gpt-4o-mini，JSON 模式 |
| 派發路由（純 Python） | ✅ | `intents/router.py` |
| 制式綁定訊息（綁定成功 / 待驗證）| ✅ | `features/identity/notifications.py`，verify/cron/manual bind 共用 |
| MessageLog / Task / LLMRun / ToolCallLog 稽核 | ✅ | `storage/repos/` |
| OpenAI 429 retry + Retry-After | ✅ | `integrations/openai_client.py` |
| OpenAI response_format JSON 模式 | ✅ | 同上 |
| Embedding 快取（FAQ + History numpy）| ✅ | `features/faq/search.py` |
| BLAS DLL workaround（element-wise dot）| ✅ | 同上 |
| MSSQL 雙連線（CBAS_LineBot + CBAS）| ✅ | `storage/db_linebot.py` + `db_cbas.py` |
| AS400 (DB2 for i) 連線 | ✅ | `storage/db_as400.py` |
| Teams Power Automate URL | 🟡 | 105070 監控 script 已知，待加進 `.env` |
| 排程器（APScheduler）| ✅ | identity 17:00 同步已上；之後 miner 等可共用 |
| Admin 統一 dashboard（HTML/JS）| ✅ | `dashboard.html` + `/ws/dashboard` + `/internal/notify/*` |
| 中控 → bot 即時通知（WS broadcaster）| ✅ | `api/dashboard_state.py` |
| bot → admin 即時通知 client | ✅ | `integrations/admin_client.py`，fire-and-forget |
| Cloudflare Tunnel + 一鍵啟動 | ✅ | `start_all.ps1` / `start_tunnel.py` (`--protocol http2`) |

---

## 模組擁有者表（建議分工）

| Owner | 模組 |
|---|---|
| 主路徑（必交付）| `features/identity` `features/order` `features/quota` `features/faq` `features/settlement` |
| 整合（後段）| `features/order_rejection` `features/trade_lookup` |
| 持續學習 | `features/learning` |
| 平台 | `core` `agent` `storage` `integrations` `api` `intents` |

---

## 開發守則

- **新增功能 = 新建 / 編輯 一個 `features/<name>/` 資料夾**，不要污染其他 feature
- 每個 feature 標準三檔：`handler.py` / `repo.py` / `admin.py`
- LLM 只負責分類與抽取結構欄位 + handler 內的子任務（如 FAQ 答案改寫），**所有副作用由 Python 執行**
- 制式回覆 / push 由 handler 自己負責；不要丟回給 LLM 做收尾
- 每個 feature 的 `repo.py` 只處理自己擁有的表
- 任何跨 feature 的耦合都要走 import（不要直接 SQL JOIN 別人的表）
- 每完成一個子功能 → 更新本檔 + STATUS.md
