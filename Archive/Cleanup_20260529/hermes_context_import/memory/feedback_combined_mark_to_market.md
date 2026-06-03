---
name: 合併績效用 mark-to-market 不用 closed-trade
description: combined.html 的 Net/MDD/Sharpe/Sortino 必須用每日 MTM (含未實現浮動), 不只 trades.csv exit-date 累積
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
**規則** (Wayne 2026-05-05 third clarification):

`Dashboard/aggregator/renderers.py` 的 combined.html compute() 用 **mark-to-market 每日 cum P&L**, 不用 closed-trade exit-date events.

**為什麼**:
- closed-trade 只有 exit-date 才有事件 → 持倉期間的浮動損益完全沒進去 → MDD 被低估
- closed-trade Sharpe 來自 sparse exit-date returns, 不是每日 mark-to-market
- 自營交易員每日要看真實 mark-to-market, 不能等持倉平倉才看 PnL

**口徑**:
- **Stocks** (compounded equity ratio):
  ```python
  daily_r[t] = equity[t] / equity[t-1] - 1
  daily_pnl[t] = capital_default × daily_r[t]    # fixed-amount, 不複利
  cum_mtm[t] = Σ daily_pnl[1..t]
  ```
- **Futures** (TWD cum P&L):
  ```python
  cum_mtm[t] = equity[t]    # equity 本身已是 MTM cum P&L
  ```

JS 端 scale:
- stocks: scale = user_cap / default_cap
- futures: scale = user_contract_mult

**檔案**:
- `aggregator/renderers.py::_build_mtm_daily_pnl()` — 從 equity.csv 計算 MTM cum
- `_build_strategy_payload()` 加 `mtm_dates`, `mtm_cum` 欄位
- combined.html JS `compute()` 改用 `s.mtm_dates / s.mtm_cum` (closed-trade `fa_cum` 留 fallback)
- UI label 全改 "Mark-to-market" / "MTM" (前一輪的 "Closed-trade" 都換掉)

**實測差異** (5/5 跑完):
| 策略 | closed_cum | mtm_cum | 差異原因 |
|---|---:|---:|---|
| broker_7branch | 40.3M | 43.9M | MTM 含每日浮動, MDD 更準 |
| broker_branch_v2 | 26.8M | 43.5M | 持倉期間大幅獲利浮動, closed 漏掉 |
| laowang_e1e21 | 110.4M | 97.9M | 時間切片不同 (closed 累到 2026, MTM 含 2015~2026 全程) |
| momentum_v7b | 62.9M | 30.6M | MTM 從 TWD equity 換算回 fixed-amount, 不複利 |
| tx_boll_30m | 2.46M | 2.46M | futures equity 已是 MTM, 一致 |
| tx_rsi_hedge | 0.87M | 0.87M | 同上 |

數據點 (data points):
- closed: 74~1122 (只有 exit dates)
- MTM: 1234~2678 (每個交易日) — MDD 計算更精確

**Why**: Wayne 2026-05-05 第三輪說 "我要的是 mark-to-market 的績效, 不是已實現的績效. 不管期貨或是股票都是要 market to market".

**How to apply**:
1. equity.csv 必須是 daily, 不可只 sparse trade-date
2. 加新策略時 producer 要寫 daily equity (compounded ratio for stocks, TWD cum P&L for futures/net_twd)
3. aggregator 自動從 equity.csv 算 MTM, 不需 producer 額外寫 fixed_amount_daily_equity.csv
