---
name: trading-indicators
description: Custom trading indicator definitions used by the user for stock and futures strategy development. Use this skill whenever the user mentions 高控, 低控, or references custom control-line indicators in the context of trading strategy development, backtesting, stock screening, or market analysis. Also trigger when the user discusses price filters based on period highs/lows divided into zones, or asks about their custom indicator logic.
---

# Custom Trading Indicators

This skill defines the user's proprietary indicators so that Claude can correctly interpret, implement, and reason about them during strategy development and backtesting.

## 高控 / 低控 (High Control / Low Control)

These indicators divide the recent price range into three equal zones to identify where the current price sits relative to its recent trading range.

### Calculation

Given a period (daily, weekly, monthly):

1. Look back 12 bars (including the current bar)
2. Find the **highest high** and **lowest low** across those 12 bars
3. Compute the range: `range = highest_high - lowest_low`
4. **高控 (High Control)** = `lowest_low + range × (2/3)` — the upper third boundary
5. **低控 (Low Control)** = `lowest_low + range × (1/3)` — the lower third boundary

The 12-bar lookback is fixed and does not change.

**IMPORTANT:** The control lines are always calculated using **highest high** and **lowest low** prices (最高價/最低價). But when comparing against control lines for trading decisions (entry/exit), use **closing price (收盤價)** unless explicitly stated otherwise.

### Frequency Variants

The period determines what "12 bars" means:

| Name | Period | Lookback |
|------|--------|----------|
| 日高控 / 日低控 | Daily K-bars | 12 trading days |
| 周高控 / 周低控 | Weekly K-bars | 12 weeks |
| 月高控 / 月低控 | Monthly K-bars | 12 months |

### Weekly Control Lines — Intraweek Dynamic Update

For weekly control lines (周高控/周低控), the values update **every trading day** as the current week progresses:

1. Take the **11 most recent completed weeks** of high/low data
2. Add the **current (incomplete) week's high/low up to today**
3. Compute 12-week highest high and lowest low from the above
4. Calculate 周高控 and 周低控

This means 周高控/周低控 can change intraweek as new daily highs/lows are established. Trading decisions compare the **daily closing price** against the **current day's周高控/周低控**.

### Python Implementation

```python
import pandas as pd
import numpy as np

def high_control(high: pd.Series, low: pd.Series, period: int = 12) -> pd.Series:
    """Calculate 高控 (High Control) — upper 1/3 of recent range."""
    highest = high.rolling(period).max()
    lowest = low.rolling(period).min()
    return lowest + (highest - lowest) * (2 / 3)

def low_control(high: pd.Series, low: pd.Series, period: int = 12) -> pd.Series:
    """Calculate 低控 (Low Control) — lower 1/3 of recent range."""
    highest = high.rolling(period).max()
    lowest = low.rolling(period).min()
    return lowest + (highest - lowest) * (1 / 3)
```

#### Weekly Control Lines with Intraweek Update (for daily-level backtesting)

```python
def weekly_control_daily(close, high, low):
    """
    Calculate 周高控/周低控 for every trading day, including current week's
    incomplete data. Returns two Series (daily_whc, daily_wlc).
    """
    weekly_h = high.resample('W-FRI').max().dropna()
    weekly_l = low.resample('W-FRI').min().dropna()
    c_week_period = close.index.to_period('W-FRI').astype(str)

    daily_whc = pd.Series(np.nan, index=close.index)
    daily_wlc = pd.Series(np.nan, index=close.index)

    for i in range(len(close)):
        cur_period = c_week_period[i]
        # Current week's high/low up to today
        week_mask = c_week_period[:i+1] == cur_period
        cur_week_h = high.iloc[:i+1][week_mask].max()
        cur_week_l = low.iloc[:i+1][week_mask].min()

        # Past 11 completed weeks
        cur_dt = close.index[i]
        past_weeks_h = weekly_h[weekly_h.index < cur_dt].tail(11)
        past_weeks_l = weekly_l[weekly_l.index < cur_dt].tail(11)

        if len(past_weeks_h) < 11:
            continue

        # 12-week range (11 completed + current incomplete)
        highest_12w = max(past_weeks_h.max(), cur_week_h)
        lowest_12w = min(past_weeks_l.min(), cur_week_l)
        rng = highest_12w - lowest_12w
        if rng > 0:
            daily_whc.iloc[i] = lowest_12w + rng * (2 / 3)
            daily_wlc.iloc[i] = lowest_12w + rng * (1 / 3)

    return daily_whc, daily_wlc
```

### Usage as Filters

The user typically uses higher-timeframe control lines as **filters** for lower-timeframe strategies. For example:

- Trading on daily bars, but requiring price to be **above 月高控** to enter long positions
- Using 周低控 as a stop or caution level for daily strategies
- "突破周低控" means closing price crosses above 周低控
- "跌破周高控" means closing price drops below 周高控

The general logic: higher-timeframe control lines act as permission gates — they don't generate signals themselves, but they allow or block signals from the primary timeframe.

### Spread Filter

周高低控相差% = (周高控 - 周低控) / 周高控

When spread is small (< 5%), the market is in consolidation — control line breakouts/breakdowns are less meaningful. The user may require spread > 5% before triggering exit signals.

## 絕對金額報酬法 (Fixed Capital Return Method)

When evaluating strategy performance, the user prefers **fixed capital per trade** instead of compounding:

### Calculation

1. Each trade invests a fixed amount (e.g., 10,000,000)
2. P&L per trade = fixed_capital × (exit_price / entry_price - 1)
3. Cumulative P&L = sum of all trade P&Ls
4. MDD = maximum peak-to-trough of cumulative P&L
5. Return % = cumulative P&L / fixed_capital

### Key Metrics to Report

| Metric | Description |
|--------|-------------|
| 每次投入 | Fixed capital per trade |
| 總累計損益 | Sum of all trade P&Ls |
| 最大回撤 | Max drawdown of cumulative P&L curve |
| MDD/本金 | MDD as % of fixed capital |
| 勝率 | Win trades / total trades |
| 平均獲利 | Average P&L of winning trades |
| 平均虧損 | Average P&L of losing trades |
| 盈虧比 | Avg win / |Avg loss| |

### Python Implementation

```python
def fixed_capital_report(trades, capital=10_000_000):
    """
    trades: list of (entry_date, exit_date, entry_price, exit_price)
    """
    cum_pnl = 0
    peak_pnl = 0
    mdd = 0
    results = []

    for entry_d, exit_d, buy, sell in trades:
        pnl = int(capital * (sell / buy - 1))
        cum_pnl += pnl
        peak_pnl = max(peak_pnl, cum_pnl)
        dd = cum_pnl - peak_pnl
        mdd = min(mdd, dd)
        results.append({
            'entry': entry_d, 'exit': exit_d,
            'buy': buy, 'sell': sell,
            'pnl': pnl, 'cum_pnl': cum_pnl, 'dd': dd
        })

    wins = [r for r in results if r['pnl'] > 0]
    losses = [r for r in results if r['pnl'] <= 0]

    print(f"總累計損益: {cum_pnl:+,d}")
    print(f"最大回撤:   {mdd:+,d} ({mdd/capital:+.2%})")
    print(f"勝率:       {len(wins)}/{len(results)} = {len(wins)/len(results):.0%}")
    if wins:
        print(f"平均獲利:   {sum(r['pnl'] for r in wins)/len(wins):+,.0f}")
    if losses:
        print(f"平均虧損:   {sum(r['pnl'] for r in losses)/len(losses):+,.0f}")

    return results, mdd
```
