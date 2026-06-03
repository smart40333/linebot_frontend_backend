---
name: Dashboard holdings.csv 是「目前策略持倉」(執行今日訊號前)
description: 4 個股票策略的 holdings.csv 只放 HOLD, 不放今日 BUY/SELL; UI 標「目前策略持倉（執行今日訊號前）」
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
**規則** (Wayne 2026-05-05 second clarification):

`Dashboard/strategies/{stocks}/outputs/holdings.csv` 的語意是:
> **目前策略持倉**, 在執行今日訊號 (BUY/SELL)「**前**」, 策略已持有的部位.
> 等同於「今日 Action = HOLD 的標的」.

**holdings.csv 不應包含**:
- 今日要 BUY 的標的 (還沒買)
- 今日要 SELL 的標的 (要賣的不顯示為 HOLD)

**holdings.csv 不是**:
- 券商實際庫存
- 已成交持股
- 真實帳戶部位

Wayne 自己處理券商實際倉位對帳, dashboard 不負責.

**契約欄位** (寫到 stats.json.asset_class_specific):
```json
{
  "position_semantics": "strategy_positions_before_actions",
  "positions_are_broker_actual": false,
  "positions_include_actions_for_execution_date": false,
  "positions_exclude_pending_buys": true,
  "positions_exclude_current_sells": true
}
```
期貨 (futures) 標 `live_intraday_state` (反映 production state.json).

**UI 必須**:
- 標題: 「目前策略持倉（執行今日訊號前）」
- 說明區塊明示三點: BUY 不會在本表; SELL 不會顯示為 HOLD; 本表只列 HOLD.

**aggregator 端**:
- `readers.StrategyView.position_semantics` 預設 stocks→before_actions, futures→live_intraday_state
- 若 stats.json 有顯式 `position_semantics`, 以 stats 為準
- `consistency_issues()` 對 before_actions 模式檢查:
  - BUY 不應在 holdings (還沒買)
  - SELL 不應在 holdings (要賣的不該顯示為 HOLD)
  - hedge ETF (00632R/00633L) 例外
- legacy after_actions 模式仍支援 (向後相容), 邏輯反向

**Why**: Wayne 第二次澄清 — 第一次說「執行後應有持倉」, 第二次改回「執行前目前持倉」. 理由: 還沒買的不該變 HOLDING; 要賣的不該顯示為 HOLD.

**How to apply**: 加新股票策略時:
1. 在 output adapter 過濾 holdings — 排除 entry_date == today 的 BUY, 排除 today's SELL (這些已從 holdings dict del)
2. stats.json `asset_class_specific` 寫 5 個 metadata 欄位 (見上)
3. UI 端 (renderers) 自動顯示「目前策略持倉（執行今日訊號前）」+ alert 區塊

**現況** (2026-05-05 second clarification 後):
- broker_7branch / broker_branch_v2 / laowang_e1e21 已重跑, holdings 0 BUY / 0 SELL
- momentum_v7b 程式碼已改, 等下次 13:30 MSSQL 後執行才會生效 (目前舊 holdings 還有 5 筆 BUY)
- consistency_issues() 對 3 已修策略回傳 0 issues
