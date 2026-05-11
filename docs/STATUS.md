# CBAS LineBot 開發進度

最後更新：2026-05-06

---

## 1. 現行架構（一句話）

> **單次分類 → 確定性派發**：每則客戶訊息走一次 cheap LLM 分類（JSON-only）抽出意圖與必要欄位，後續所有副作用（綁定、寫 CSV、發 Teams、push LINE）都由純 Python handler 執行；LLM 不負責決策。

```
LINE webhook  →  orchestrator
                   ├─ resolve_customer (DB)        ← 沒 LLM
                   ├─ classify_message            ← gpt-4o-mini, JSON-only
                   └─ router.dispatch(intent)     ← 純 Python
                         └─ features/<x>/handler.py
                              ├─ deterministic side effects
                              ├─ optional focused LLM call (e.g. answer phrasing)
                              └─ push LINE + log MessageLog + close Task
```

七個 intent，每個對應一個 handler：

| Intent | 範例訊息 | Handler 行為 |
|---|---|---|
| `identity` | `王一二 abc@abc.com` | 純 Python：DB 查 `(CUSNAME, Email)`；唯一未綁→bind+push「綁定成功」；否則→Pending_Identify+push「待驗證」 |
| `order` | `買36913 8張 122.65` | 欄位齊→寫 CSV+OrderLog+push 收件回覆；缺欄位→push 詢問；未綁→push 提示先綁定 |
| `quota` | `還有額度嗎` | INSERT Quota_Asking + push 確認 |
| `settlement` | `我明天要繳多少交割款` | INSERT SettlementRelay + Power Automate 轉 Teams + push 收件回覆 |
| `cbas_qa` | `CBAS 賣回是什麼` | search_faq → 高分用 LLM 改寫答案；低分→handoff |
| `system_help` | `中台按鈕沒跑出來` | 同 `cbas_qa`，共用 FAQ handler |
| `unclear` | `哈哈哈` | push 澄清提示 + waiting_user |

---

## 2. 完成項目

### 2.1 平台基礎建設
- ✅ FastAPI bot webhook (`:8000`) + admin (`:8002`)
- ✅ 中控 Dashboard HTML（CBAS Console，Fraunces+IBM Plex+JetBrains Mono）
- ✅ WebSocket 即時推送（unbound list / pending / quota / activity feed）
- ✅ Cloudflare Quick Tunnel 一鍵啟動腳本（`start_all.ps1` / `start_tunnel.py`，`--protocol http2` 繞過公司網路 UDP block）
- ✅ APScheduler，admin lifespan 帶起 17:00 Asia/Taipei daily cron

### 2.2 資料層
- ✅ MSSQL 雙連線：`CBAS_LineBot`（bot 自有）+ `CBAS`（讀+upsert Quota_Asking）
- ✅ AS/400 連線（DSN=PSCDB / FSP631）
- ✅ 16 張表 schema：Task / MessageLog / LLMRun / ToolCallLog / OrderLog / QuotaInquiryLog / SettlementRelay / HandoffLog / FAQ / History / KnowledgeDraft / Knowledge / LineID / Pending_Identify / CB_Info / Quota_Asking
- ✅ FAQ ingest（cbas_qa.pptx → 18 條，附 embedding）
- ✅ History ingest（1 754 個歷史對話檔，459 564 row，93 455 帶 embedding）
- ✅ Embedding 快取 + element-wise cosine（繞 BLAS DLL bug）

### 2.3 Identity（C 道：身分綁定）
- ✅ `intents/classifier.py` 抽 `name + email`
- ✅ `features/identity/intake._verify_and_bind_or_queue` 純 Python 比對 + 綁定 / 暫存
- ✅ AS400 → SQL 同步（17:00 cron + `POST /api/identity/sync-now`），`MERGE` 不動既有 `LineID` 綁定
- ✅ `features/identity/notifications.py` 制式訊息（綁定成功 / 待驗證）
- ✅ Dashboard：未綁 LINE 用戶清單（in-memory ring）、Pending_Identify、推播偏好、手動綁定/解綁

### 2.4 Order（A 道：下單）
- ✅ `features/order/handler.py` 自訂 CSV 寫入（cp950，逐字符匹配中台格式）
- ✅ OrderLog 寫稽核
- ✅ 缺欄位回詢問（單輪非多輪）
- ✅ 未綁阻擋 + 提示先綁定

### 2.5 Quota（B 道：詢問額度）
- ✅ `features/quota/handler.py` INSERT Quota_Asking + log + dashboard 即時刷新
- ✅ Dashboard 額度面板：今日 / 14 天彙總 / 14 天明細 / 手動新增 / 刪除

### 2.6 Settlement（交割款）
- ✅ `features/settlement/handler.py` SettlementRelay + Teams Power Automate + push 收件回覆
- ✅ Dashboard `/api/relays` 列表

### 2.7 FAQ / system_help
- ✅ `features/faq/handler.py` search_faq → 高分用 LLM 改寫；低分→search_history→低分→handoff
- ✅ FAQ + History 兩階段 fallback

### 2.8 Admin / 中控平台
- ✅ 30 個 REST endpoint：identity / orders / quota / relays / tasks / messages / llm-runs / tool-calls / sync-now / internal/notify/*
- ✅ WebSocket `/ws/dashboard`
- ✅ 即時 activity feed：BIND / UNBIND / PENDING / QUOTA / SYNC / WS

### 2.9 稽核 & 學習
- ✅ 每則訊息 → MessageLog；每次分類 → LLMRun；每次工具呼叫 → ToolCallLog
- ✅ FAQ + History ingest pipeline

---

## 3. 進行中 / 部分完成

| 項目 | 狀態 | 備註 |
|---|---|---|
| `cbas_qa` handler 答案改寫品質 | 🟡 已可運作但未調 prompt | 18 條 FAQ 樣本太少，門檻 0.75 偏嚴；之後可降到 0.65 並結合 history |
| 多輪 Order slot fill | 🟡 缺欄位會詢問但下一輪訊息沒繼承前輪 state | 需要在 classifier / handler 讀 `Task.StateJson` |
| Pending → 17:00 自動綁定回推 | ✅ 流程完整 | 已驗 |
| Dashboard 推播設定 UI | ✅ 後端 + 切換按鈕已連 | 還沒測 LINE 真的有觸發各 push 類型 |
| 多 instance 同步狀態 | ⚠️ 目前單機 in-memory ring | 之後上 prod 要改 Redis 或 DB-backed broadcast |

---

## 4. 待做（按優先順序）

### 4.1 訓練 + 模型
- ⬜ Order handler：用 active_task.state 做多輪 slot fill（記住 code/qty 等到 price 補上）
- ⬜ Classifier evals：跑 100 個歷史對話標 ground-truth，跑分類器算 accuracy / F1，目前只有 7 個手動樣本
- ⬜ FAQ ingest 改進：把 cbas_qa.pptx 重新人工切 + 補強答案 → 提升 search_faq score

### 4.2 業務功能延伸
- ⬜ **A-2 額度不足回推**：105070 monitor 處理完 → callback `POST /internal/order-rejection/{order_log_id}/resolved` → push 客戶結果
- ⬜ **B-1-1 業務 Approve/Not**：dashboard 加批准 / 拒絕按鈕 → push 客戶結果（綁定 Quota_Asking 流程）
- ⬜ **A-1-1-1 後台完成下單**：dashboard 加「標記下單完成」按鈕 → push 客戶
- ⬜ **E 委託/成交查詢**：等你給的另一支既有 script，做 push 整合（目前 SKIP）

### 4.3 學習迴路
- ⬜ `learning/miner.py`：掃 Task / MessageLog / handoff_log，挖出未解 / 重複 / 低分案例
- ⬜ `learning/qa_generator.py`：把 cluster 寫成 KnowledgeDraft（含 risk_level）
- ⬜ Dashboard：KnowledgeDraft 審核 UI（approve / reject / merge → Knowledge）

### 4.4 維運
- ⬜ Production tunnel：申請固定 hostname（例如 `bot-dev.psccbas.com`），免每次重貼 LINE webhook
- ⬜ Logging：把 stdout 改 rotating file + 接 sentry
- ⬜ `Pending_Identify` TTL：超過 N 天未處理 → 標 expired
- ⬜ AS400 同步異動稽核：哪幾筆 insert / update 寫到 Sync_History 表
- ⬜ 多客戶並發測試（單 LINE webhook 同時收 N 則）
- ⬜ Dashboard：KPI 卡（今日下單數 / 額度詢問 / 未解 handoff）

### 4.5 安全
- ⬜ `/internal/notify/*` 加 shared-secret header（目前 trust localhost）
- ⬜ Admin REST 加基本 auth
- ⬜ 把 `.env` secrets 改成從 vault / 環境變數而非檔案

---

## 5. 程式碼結構

```
src/cbas_linebot/
├── core/                       config / logging
├── domain/                     enums + Pydantic schemas
├── integrations/               openai / line / teams / admin_client
├── storage/
│   ├── db_linebot.py           CBAS_LineBot 連線
│   ├── db_cbas.py              CBAS 連線
│   ├── db_as400.py             AS/400 連線 (DSN=PSCDB)
│   └── repos/                  跨 feature 共用稽核表
├── intents/                    ★ 入口 — 分類器 + 派發
│   ├── classifier.py           單次 LLM call → IntentResult
│   └── router.py               intent → handler dispatch
├── agent/orchestrator.py       resolve → log → classify → dispatch
├── features/                   ★ 每個業務一個資料夾
│   ├── identity/               (handler + intake + notifications + sync + scheduler + admin + repo)
│   ├── order/                  (handler + admin + repo)
│   ├── quota/                  (handler + admin + repo)
│   ├── settlement/             (handler + admin + callback + repo)
│   ├── faq/                    (handler + search + admin + repo)
│   ├── unclear/                (handler)
│   ├── order_rejection/        (callback stub — A-2 道，待實作)
│   ├── trade_lookup/           (skip — 整合既有外部 script)
│   └── learning/               (ingest_faq + ingest_history + miner stub + qa_generator stub)
├── api/                        FastAPI apps + dashboard.html + websocket
└── cli/                        run_bot, run_admin
```

---

## 6. 重要設計決策（為什麼這樣做）

| 決策 | 理由 |
|---|---|
| LLM 只做分類，不做決策 | 之前 agent loop 出過幻覺 — 看到歷史對話「您已綁定」就認定客戶綁好了。把判定權交給 Python，杜絕這類問題 |
| 每個訊息只跑一次 LLM | gpt-4o-mini JSON-only call ≈ 100ms，比多輪 tool-calling 快又便宜，分類也夠準 |
| 制式綁定訊息由系統推播 | 一致性 — verify success / pending / admin manual bind 都用同一份文案 |
| element-wise cosine | Python 3.14 + numpy 2.3 + Windows conda 的 BLAS DLL 衝突，繞掉就好 |
| `--protocol http2` cloudflared | 公司網路 block 了 UDP 7844 |
| AS400 sync 用 MERGE | 永遠不動 LineID 欄位（避免清掉現有綁定）；OUTPUT $action 算 insert/update 數 |
| 暗色 + Fraunces + Plex + JetBrains Mono | 生財經味、避開 AI slop 通用感 |

---

## 7. 已淘汰的東西（不要再用）

- ❌ Agent tool-calling loop（`tool_choice="required"` + `@register` decorator + `ToolContext`）
- ❌ `agent/prompts.py SYSTEM_PROMPT`（取代為 classifier 的 `intents/classifier.py:SYSTEM`）
- ❌ `features/<x>/tools.py` 各 register 工具（取代為 handler.py + 純 Python）
- ❌ orchestrator chat-history 注入（每輪只看 ground truth + 當前訊息）
- ❌ verify_identity 工具（取代為 deterministic intake）

---

## 8. 怎麼跑

```powershell
# 一鍵起 admin + bot + cloudflare tunnel
.\scripts\start_all.ps1

# 看 tunnel URL：tunnel 視窗印出 PUBLIC URL + WEBHOOK URL
# 把 webhook 貼到 LINE Developer Console（測試 channel）

# Dashboard
http://127.0.0.1:8002
```

`.\scripts\stop_all.ps1` 一鍵關。`scripts/env_check.py` 任何時候跑健康檢查。
