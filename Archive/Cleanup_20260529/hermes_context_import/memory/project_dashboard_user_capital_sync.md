---
name: Dashboard 可調資本 + 固定金額績效 (combined.html)
description: 拖動 combined.html 的「資本(萬)」/「口數倍率」會即時改變所有頁面顯示金額; 績效 metrics 用 trades 累加固定金額 (非 CAGR)
type: project
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 設計

**Storage**: `localStorage['dashboard_user_capital_v2']` 結構:
```json
{ "stocks": { "broker_branch_v2": 2000, "laowang_e1e21": 2500 },
  "futures": { "tx_boll_30m": 5, "tx_rsi_hedge": 3 } }
```
- stocks 值 = capital_wan (萬)
- futures 值 = 口數倍率 (default 1)

**全頁同步機制** (`aggregator/templates/base.html` 內建 JS):
1. 每頁 `_wrap_base()` 注入 `window.STRATEGY_DEFAULTS = {id: {capital_wan_default, asset_class}}`
2. 每個可變金額 cell 渲染為 `<td data-strategy="<id>" data-base-wan="<原始萬>">{value}</td>` (透過 `_scalable_td()`)
3. `DOMContentLoaded` 時 `__rescaleAmounts()` 讀 storage, 對每個 cell 算 `scale = user_cap / default_cap` (futures: scale = mult), 改寫 textContent
4. 「本日預計買進總額」KPI 標 `data-kpi-total-buy`, 重算公式 = Σ `tr.row-buy` 的 base_wan × 10000

## 固定金額績效 (取代 CAGR)

對應 user "我是自營交易員, 每年都只有固定金額" 的需求.

**Stocks 計算**:
- per-trade 投入 = `capital_wan × 10000 / TOP_N` (TOP_N 假設 = 10, uniform)
- 每筆 trade.return_pct → P&L_TWD = ret × per_trade_amount
- 累積曲線 = Σ events (依 exit_date 排序, daily aggregate)

**Futures**:
- 直接用 trade.pnl (per contract) × user 口數倍率
- 不需 capital 概念 (口數即金額)

**JS payload 結構** (window.STRATEGY_PAYLOAD):
- `fa_dates / fa_cum`: daily cumulative P&L at default capital
- `fa_events`: [{d, p}] 個別 trade 事件 (給年度 P&L 加總用)
- 即時計算: scale × fa_cum 後跨策略加總 (date union, forward-fill)

**Stats**:
- Net TWD = cum[-1]
- MDD TWD = peak-to-trough
- Sharpe / Sortino: 用 daily ΔP&L / total_capital 當 ret, ×√252
- Yearly P&L = Σ events 依 year 加總
- Yearly MDD = combined cum 在每年內 peak-trough

**v2 weight 欄 (2026-05-04 補正)**:
broker_branch_v2 trades.csv 多寫一個 `weight` 欄 (1.0 普通 / 2.0 加倍), `_build_fixed_amount_events` 讀此欄 → factor = weight / TOP_N. 1229 trades 中 232 筆 (~19%) 是 2×. 修正後 v2 lifetime P&L 從 14.5M 上修到 26.8M (+85%).
其他 stocks 策略 (broker_7branch / momentum_v7b / laowang) 都是 1× uniform, 無此欄沿用 1/TOP_N fallback.

## 檔案

- `aggregator/templates/base.html` — 全頁 rescale JS
- `aggregator/renderers.py`:
  - `set_strategy_defaults()` / `_STRATEGY_DEFAULTS_JSON` — 注入 window.STRATEGY_DEFAULTS
  - `_scalable_td()` — 產 data-strategy/data-base-wan cell
  - `_build_fixed_amount_events()` / `_aggregate_to_daily_cum()` — trades → cum P&L
  - `render_combined_page()` — combined.html (純 client-side fixed-amount)
- `aggregator/aggregate.py` — 開頭呼叫 `set_strategy_defaults()`

## 用法

1. 開 combined.html
2. 修改任一策略「資本(萬)」或「口數倍率」 → 即時看合併曲線/年度 P&L 變化
3. 點「💾 儲存並套用全站」 → localStorage 寫入 `dashboard_user_capital_v2`
4. 重新整理 總表/股票/期貨 任一頁 → 顯示金額自動套用 user 設定
5. 「↺ 重設預設值」回到 meta.json 預設 (但要再點儲存才會同步全站)
