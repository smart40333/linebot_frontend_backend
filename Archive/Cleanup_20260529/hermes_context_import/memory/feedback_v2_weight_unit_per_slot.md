---
name: broker_branch_v2 Dashboard 顯示金額要 / TOP_N
description: v2 strategy h.weight 是「per-slot 倍率」(1.0/2.0), 不是 fraction; 顯示金額要再除以 TOP_N
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
broker_branch_v2 的 `h.weight` 是 1.0 (普通) / 2.0 (確認加倍) 的 **倍率**, 不是像 broker_7branch 的 fraction (0.1).

寫 dashboard outputs 時要 `_w = h.weight / TOP_N`, 這樣 capital=1200萬 / TOP_N=10 / 倍率=1 → 120萬 (per-slot 顯示金額), 倍率=2 → 240萬, 跟 production combined_dashboard pct 公式 (`capital × MW/100` with MW=10) 結果一致.

避險 ETF (00632R) 的 weight 來自 `hedge_ratio` (0.35 fraction), 已是整體 fraction, **不需** 再除 TOP_N. 所以 hedge mv = 1200 × 0.35 = 420 萬.

**Why:** 原本 `_w = h.weight` 直接代入, 1.0 → 1200萬 / 2.0 → 2400萬, 過大 10 倍. 用戶 2026-05-04 抓到 "120/240萬 才對, 現在都 *10".

**How to apply:** 寫 Dashboard mirror 的 output adapter 時, 看清楚原版 `h.weight` 的語意 (倍率 vs fraction), 不一致就要除 TOP_N. 4 個股票策略中只有 v2 是「倍率」型, 其他三個 (broker_7branch / momentum_v7b / laowang) 都是 fraction.
