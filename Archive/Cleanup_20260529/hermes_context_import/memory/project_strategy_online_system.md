---
name: 線上策略系統 (4 策略 + combined)
description: Strategy/Online/ 完整文件已寫進該目錄的 CLAUDE.md, 涵蓋 4 策略 + FCB 換股 + Action 邏輯 + dashboard
type: project
originSessionId: 6638f9a7-ace9-43c2-a831-9db982b568d1
---
## 系統概覽

`d:/Claude_Code/Strategy/Online/` 目錄下有 4 個生產策略 + 1 個合併入口:

| 策略 | Signal CSV prefix | 進場邏輯重點 |
|------|-------------------|--------------|
| broker_7branch_strategy | `broker_7branch` | 7家分點訊號 + close>60MA 濾網 + FCB swap |
| broker_branch_v2 | `broker_branch_v2` | 永豐金內湖累計淨買超 + 篩選器 + FCB swap + 00632R 避險 |
| momentum_v7b_live | `momentum_v7b` | 動能 V7b, 選股池 = FCB 標的, custom engine |
| laowang_e1e21 | `laowang_e1e21` | E1+E21 量滾量, 手動狀態機 + FCB swap |

跑 `combined_performance.py` 一次產出全部策略 CSV + 合併績效 + Dashboard.

## FCB 標的清單

來源: MSSQL `TradeStockFuture` (`p09` 股期 + `cmConvertibleBond` CB underlying)。
產出 `data/daily_futures_cb.csv`，各策略執行時用 subprocess 自動更新非今日版本。

**Why:** 之前用 CMoney (PCAX), 改用 MSSQL 後資料更穩 + 過濾掉到期 CB.
**How to apply:** 不要在策略檔裡 `from daily_futures_cb import ...` (跨目錄 import IDE 會跳錯), 用 subprocess + 讀 CSV.

## Action (BUY/SELL/HOLD) 判斷規則

**只看 `entry_dt vs last_date`, 不可用 `datetime.now()`**.

- BUY: `entry_dt == last_date` (signal_date 開盤要買)
- SELL: `exit_date == last_date` (signal_date 開盤要賣)
- HOLD: `entry_dt < last_date`

**Why:** 4/27 14:00 跑時若 finlab 還沒給 4/27 資料, dashboard 仍須顯示「4/27 該買賣的」, 不能因為 real-time 過了 4/27 開盤就過濾掉訊號. 詳見 CLAUDE.md "Action 判斷規則" 章節.
**How to apply:** 任何 Signal CSV 的 Action 欄都用這個規則, 別引入 real-time today.

## 換股機制 (FCB Swap)

3 個策略 (7branch / v2 / laowang) 都加了相同模式:
- 持倉滿時, 候補有 FCB 且 ranking > 最弱持倉 → 換入
- 每天最多 2 檔
- ranking: 7branch=權重, v2=cum_net, laowang=z-score

**Why:** FCB 標的可以做避險 (買股票同時賣股期/CB), portfolio 多一些 FCB 對沖更靈活. 實測三策略 CAGR 都微幅提升 +0.3% ~ +0.7%, MDD 沒惡化.
**How to apply:** 完整邏輯在 CLAUDE.md "換股機制 (FCB Swap)" 章節, 包含每策略的 ranking 指標、實測績效、必須在「進場時」做換股 (不可事後截斷).

## 完整文件位置

`d:/Claude_Code/Strategy/Online/CLAUDE.md` (535 行) — 涵蓋:
1. 4 策略檔的角色與 sim 用法
2. combined_performance 統一入口邏輯
3. Signal CSV 檔名與 Action 規則
4. FCB 清單來源 + 自動更新
5. 換股機制 (含 ranking 指標、績效實測、原版 vs grace vs above60ma 三版比較)
6. broker_7branch 60MA 上方濾網設計
7. laowang 手動狀態機改寫
8. broker_branch_v2 避險 (HedgedReport)
9. 12 條 gotchas (含 TOP N 幽靈持倉、real-time today 禁用、etc)
10. Combined dashboard 表格統一格式 (12 欄)
