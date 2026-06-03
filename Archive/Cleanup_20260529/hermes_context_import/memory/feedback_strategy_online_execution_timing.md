---
name: FinLab sim 自動延後 1 天，手動 shift(1) 是雙重延遲 bug
description: FinLab sim() 慣例「訊號 T 產生、T+1 執行」內建自動 shift；Strategy/Online 各檔正確/錯誤狀態
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 規則：FinLab sim() 內建自動延後 1 天

**`sim(position, trade_at_price='open')` 的慣例：position[T]=1 → 在 T+1 open 成交。FinLab 已經自動 shift，使用者不需要也不應該再手動 `position.shift(1)`。**

## Why（為何重要 + 怎麼證實的）

- 官方文件（doc.finlab.tw、finlab.tw、finlab.finance/docs）三個獨立來源都說「訊號永遠是『今天產生、隔天執行』」「實際進場回延遲訊號日一天」。
- 2026-05-03 用合成資料實測（`D:\Claude_Code\Hermes\online_six_strategy_review\test_finlab_sim_timing.py`）：
  - position[2024-01-03]=1（單天訊號）→ trade return = 9.9174% = `open[01-05]/open[01-04] - 1`
  - 即 buy at 01-04 open（T+1）、sell at 01-05 open（T+2）→ **確認自動延後**
  - `resample='D'` 與 `resample=None` 行為一致（Test D/E 與 A/B return 完全相同）。
- ⚠️ 一開始我（claude）和 finlab skill 文件 best-practices.md 說 `trade_at_price='open'` 是「同日 open」，**這是錯的**，已被實測推翻。Skill 文件那段範例的描述跟 FinLab 官方/實測不符。

## 對應 Strategy/Online 各檔狀態（v3 修正）

| 策略 | 程式有 .shift(1) | 真實成交時點 | 是否正確 |
|---|---|---|---|
| **laowang_e1e21.py** | 沒有 | T close 算 → sim 自動 shift → T+1 open 進場 | ✅ **正確**（line 317 註解原本就對，作者沒誤解） |
| **broker_7branch_strategy.py** | 有（line 335） | T close 算 → 手動 shift → sim 又自動 shift → **T+2** open 進場 | ❌ **雙重延遲 bug**，慢 1 天 |
| **broker_branch_v2.py** | 有（line 561, 575） | T close 算 → 手動 shift → sim 又自動 shift → **T+2** open 進場 | ❌ **雙重延遲 bug**，慢 1 天 |
| **momentum_v7b_live.py** | N/A（自寫回測，沒用 sim） | T close 算 → T close 同日進場 | ✅ 正確（用股期 13:45 收盤同日下單，用戶 2026-05-03 確認） |

## How to apply

- **不要**再叫使用者把 `Strategy/Online/laowang_e1e21.py` 加 `position = position.shift(1)`。它本來就對。我之前 v2 報告搞錯，已撤回建議。
- **要**檢查 `broker_7branch_strategy.py:335` 和 `broker_branch_v2.py:561, 575` 移除多餘的 `.shift(1)`，移除後績效應該會稍微更好（少 1 天延遲）。但這要先做 A/B 確認（先在 Hermes 開 read-only runner 移除 shift 跑一次比對）才能改原檔。
- 任何 finlab `sim(position, trade_at_price='open')` 寫法，**預設不需要手動 shift**。
- 任何 finlab `sim(position, trade_at_price='close')` 寫法（同日收盤成交），**預設也不需要手動 shift**——sim 會把 position[T] 視為「T close 收盤後決策的訊號」，在 T close 成交。
- v2 hedge 是替代配置（main 65% + hedge 35%），程式 line 578 實作正確（用戶 2026-05-03 確認）。
- v7b 用股票期貨 13:45 收盤，13:30 現股收盤後跑策略可在 13:45 期貨收盤前下單，所以同日 close 成交是現實可行的。

## 反例：v7b 為何不適用「sim 自動 shift」

v7b 自己用 `run_backtest()` 寫回測引擎，**沒用 sim()**——完全自訂，所以不受此慣例影響。它就是「同日 close 算、同日 close 進場」設計。
