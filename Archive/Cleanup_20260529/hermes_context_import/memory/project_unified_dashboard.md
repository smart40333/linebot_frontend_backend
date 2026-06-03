---
name: Unified Dashboard 基礎建設 (2026-05-04 完成 Phase 1-4)
description: Strategy/Online/Dashboard/ 統一 dashboard 系統; auto-discovery + standard output contract + Pattern A/B migration
type: project
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 概覽

統一 dashboard 系統位於 `D:\Claude_Code\Strategy\Online\Dashboard\`, 取代原本散在 3 處的 dashboards (combined / Boll / RSI).

設計原則:
- Strategy = Producer (每策略寫 standard outputs)
- Aggregator = Consumer (掃 outputs 產 dashboard HTML)
- Auto-discovery (加新策略只要建資料夾, 不改 aggregator)
- 不動原版 production (PLAN §4.6, copy 是隔離不是分叉)

## 完整文件位置

- `D:/Claude_Code/Strategy/Online/Dashboard/PLAN.md` — 設計文件 (source of truth, 含 Standard Output Contract v1 完整 spec)
- `D:/Claude_Code/Strategy/Online/Dashboard/README.md` — 開發者指南 (加新策略 5 步驟 quickstart, 故障排解)
- `D:/Claude_Code/Strategy/Online/Dashboard/DEPRECATION_PLAN.md` — 舊版廢除計畫

## 關鍵架構決策

1. **Auto-discovery via `meta.json`** — 不維護中央 registry. 加新策略 = 新資料夾.
2. **Standard Output Contract v1** — 6 個必要檔 (meta/stats/equity/trades/holdings/last_success) + 可選檔 (signals/state).
3. **Atomic write** — `aggregator/atomic_io.py` 強制 tmp → os.replace → commit_outputs pattern, 避免 producer/consumer race.
4. **Quarantine on bad outputs** — `aggregator/validators.py` 缺欄位/version 不支援不 crash, 改紅燈顯示.
5. **三種 migration patterns**:
   - Pattern A (copy + adapter): broker_7branch / broker_branch_v2 / momentum_v7b / laowang_e1e21
   - Pattern B (import-from-production read-only): **已淘汰** — 2026-05-05 改 Pattern C
   - Pattern C (Dashboard-native, 2026-05-05): tx_boll_30m / tx_rsi_hedge 改成完全 standalone, 不 import 舊 production. 共用 `strategies/_tx_common/` framework, 資料源從 `Dashboard/tx_writer/data/twf_1m.csv` (single SQL→CSV writer) 讀
6. **三層 health 機制**:
   - Validator quarantine (缺檔)
   - Stale check (last_success.json mtime 超過 meta.stale_after_minutes)
   - Production live check (Pattern B 策略內讀 production state.json mtime, 超 N 分鐘 → stats.health="warning")
7. **Standalone aggregator scheduler** — `aggregator/run_loop.bat` 啟動每 60 秒跑 aggregate.py, dashboard 永遠 fresh, 跟所有策略 monitor 解耦.

## 6 個策略對齊 production v4.1

| 策略 | Pattern | live_or_eod | stale_after_min |
|---|---|---|---|
| broker_7branch | A | eod | 1500 |
| broker_branch_v2 | A | eod | 1500 |
| momentum_v7b | A | eod | 1500 |
| laowang_e1e21 | A | eod | 1500 |
| alpha_pulse_n5 | A (native) | eod 月頻 | 1500 (2026-05-13 加入, 1000萬, OOS Sharpe 2.00) |
| lowvol_momo_n7 | A (native) | eod 雙週頻 | 1500 (v1.1 2026-05-14: M→2W + ts 9%→12%, OOS Sharpe 1.99→2.69 但 MDD -10%→-14%) |
| tx_boll_30m | C | live (30 min) | 1500 (Dashboard freshness); writer 5 min / state 35 min |
| tx_rsi_hedge | C | live (1 min) | 1500 (Dashboard freshness); writer 3 min / state 3 min |

對帳結果 (2026-05-04 完成 Phase 3): 所有策略 stats.json 跟 production v4.1 數字一致 (CAGR/Sharpe/Sortino/MDD).

## 加新策略 (5 步驟)

1. 建資料夾 `Dashboard/strategies/{id}/`
2. 寫 strategy.py + run.bat (用 cbasenv 絕對路徑)
3. strategy.py 結尾用 `atomic_io` + `commit_outputs` 寫 outputs/
4. 跑 strategy.py 一次驗證 outputs/ 完整
5. 跑 aggregate.py, dashboard 自動納入. **0 行 aggregator 改動.**

完整範例見 `Dashboard/README.md` 「加新策略 5 步驟 quickstart」章節, 或參考既有 6 策略的 strategy.py.

## 啟動 dashboard

**單一常駐 terminal** (2026-05-05 統合): 雙擊 `D:\Claude_Code\Strategy\Online\Dashboard\run_dashboard.bat`

涵蓋: tx_writer (1 min) + tx_rsi_hedge (1 min) + tx_boll_30m (30 min) + momentum_v7b (週一~五 13:31 MSSQL + 22:00 EOD) + broker_7branch / broker_branch_v2 / laowang_e1e21 (週一~五 22:00) + aggregator (重 render HTML, 1 min). 每步走 subprocess inherit stdout, 單支 crash 不中斷 loop. registry pattern, 加新策略 = SCHEDULE 加一行.

⚠️ 別同時跑舊 `aggregator/run_loop.bat` — 會搶寫 public/*.html.

打開瀏覽器: `file:///D:/Claude_Code/Strategy/Online/Dashboard/public/index.html`

## TX 子系統 (2026-05-05 重構)

```
Dashboard/
├── tx_writer/                      # SQL → CSV single writer (Dashboard 內唯一 SQL 連線者)
│   ├── tx_writer.py                # _engine / find_near_month / fetch_minutes / append_csv / run_once
│   ├── tx_writer_monitor.py
│   └── data/
│       ├── twf_1m.csv              # 共享 1m bars (取代 C:\Py_Project\TWF.FITX HOT-Minute-Trade.txt)
│       └── writer_state.json       # active symbol + last_sync_at
├── strategies/
│   ├── _tx_common/                 # TX 策略共用 framework
│   │   ├── data_io.py              # CSV path + load_1min + resample (含 TX session day)
│   │   ├── indicators.py           # bollinger / atr / rsi
│   │   ├── live_state.py           # load/save state + SignalLog (dedupe)
│   │   ├── notify.py / times.py
│   ├── tx_boll_30m/strategy.py     # standalone, ~470 行, 不 import 舊 prod
│   └── tx_rsi_hedge/strategy.py    # standalone, ~590 行, 不 import 舊 prod (research CSV 已 copy 進 reports/)
└── run_dashboard.py / .bat         # 統一常駐 launcher (4 stocks + 2 TX + tx_writer + aggregator)

SQL credential: env vars MSSQL_HOST / MSSQL_USER / MSSQL_PASSWORD (對齊 momentum_v7b 慣例; 缺值 fail fast, 無 hardcoded fallback)
```

舊 production 路徑 `D:\Claude_Code\Strategy\Online\TX\Boll_30m\` 與 `\RSI_Hedge\` 仍存在但 Dashboard 完全不依賴, 待 user 驗證新版穩定後可整資料夾刪除.

## 廢除舊版 dashboard

舊 dashboard 仍 production 同步更新, 不影響. 等新版穩定 1-2 週後依 DEPRECATION_PLAN.md 切換 + 標 deprecated. 詳見該檔.

## 重要常數

- 環境: cbasenv (`D:/miniconda3/envs/cbasenv/python.exe`)
- contract version: 1
- atomic_io 跟 contract 在 `Dashboard/aggregator/`, producer side 也 import 這兩個
