---
name: broker_7branch records-rolling 看似 bug 實是 feature, 不要修
description: broker_7branch_strategy.py 的 5 日 rolling 是按 records 不是按交易日, 看似 bug 但 A/B 證實是策略 alpha 來源
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 規則

`Strategy/Online/broker_7branch_strategy.py` line 81-85 的 rolling 寫法：
```python
daily['rolling_net'] = daily.groupby(['broker', 'stock_id'])['net_value'].transform(
    lambda x: x.rolling(ROLLING_WINDOW, min_periods=1).sum()
)
```
**看似 bug**（按 records 滾動，不是按交易日），整個資料集 5-records 段中只 1.7% 是真連續 5 個交易日。**但不要修**——A/B 實測證實這是策略核心 alpha 來源。

## Why（A/B 實測 2026-05-03）

| 版本 | CAGR | Sharpe | Sortino | MDD | trades | 勝率 |
|---|---:|---:|---:|---:|---:|---:|
| **B 現版 records-rolling**（看似 bug） | **32.28%** | **1.84** | **3.30** | **-12.84%** | 90 | 56% |
| A 修正 days-rolling（pivot+fillna+rolling） | 18.44% | 1.18 | 2.00 | -11.78% | 170 | 47.78% |
| Δ (A-B) | -13.85pp | -0.66 | -1.30 | +1.05pp | +80 | -8.22pp |

修正版績效大幅惡化 13.85pp CAGR。

**解釋:**
- 寬窗口 records-rolling 過濾的是「對該股有長期關注的分點」（smart money 持續性）
- 嚴 5 日 days-rolling 抓的「短期密集買超」反而摻雜程式單、部位調整、scalping 等雜訊
- 策略本質的 alpha 來自 smart money persistence, 不是 5-day burst

## How to apply

- **不要把 `daily.groupby(['broker','stock_id']).rolling(5)` 改成「先 pivot 到完整 trade_dates → fillna(0) → rolling(5)」**——這會殺掉策略 alpha
- 看到 docstring 寫「一週淨買超」就以為是嚴格 5 日 rolling 是錯的；2026-05-03 已把 docstring 改成「最近 5 筆淨買超」
- 程式 line 80-101 已加完整 ⚠️ 註解 + A/B 數字 + Hermes A/B 檔案路徑保護
- 對應的 OVERLAP_THRESHOLD 重疊判定 (line 130-145) 也用相同 records-based rolling，**也不要改**
- A/B 對照 runner: `D:\Claude_Code\Hermes\online_six_strategy_review\broker_7branch_5d_rolling_ab.py`
- 診斷腳本: `D:\Claude_Code\Hermes\online_six_strategy_review\broker_7branch_5d_rolling_diagnostic.py`

## 一般教訓

看到語法疑似 bug 的策略寫法，**不要急著修**，先寫 A/B runner 對照。策略邏輯有時候「錯誤的寫法」剛好達成「對的目的」。另外不要從 docstring 字面（如「一週淨買超」）推論程式語意，必須讀 code。
