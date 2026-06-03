---
name: TX 期貨 session day 定義: 15:00 ~ 隔天 13:45
description: 計算 TX 日線 OHLC / EMA / trend filter 時, 用 session day 不是 calendar day
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
## 規則

TX 期貨一個完整的 trading day（session day）是：

**`今天 15:00 ~ 隔天 13:45`**

- 開盤: 15:00 (前一天的 calendar 日期)
- 收盤: 13:45 (今天 calendar 日期)
- 夜盤 15:00–05:00 + 日盤 08:45–13:45 屬於**同一個 session**

### 例

- 5/3 的 session = `5/3 15:00 ~ 5/4 13:45`
- 5/3 daily open = 5/3 15:00 開盤
- 5/3 daily close = 5/4 13:45 收盤
- 5/3 daily high/low = 整段 22.75 小時內的最高/最低

## Why（避免 calendar day resample bug）

pandas `resample('1D')` 用 calendar day（00:00–23:59）切, 切出來的 daily bar **不是真正的 TX trading day**:

- calendar 切的 5/3 daily close = 5/3 23:59 那根（夜盤跑一半的中段價）
- session 切的 5/3 daily close = 5/4 13:45 那根（真正收盤）

差距：calendar 模式的 daily close 比 session 模式落後 13 小時 45 分鐘. 對 daily EMA / trend filter 影響顯著.

## How to apply

- 計算 TX 日線（boll_30m, RSI_hedge 等）的 daily OHLC / EMA / SMA / trend filter, **不要直接 `df.resample('1D')`**, 要先把 timestamp 平移再 resample, 或自寫 session-day 切法.
- 標準切法（pandas）:
  ```python
  # session day 起點 = 當天 15:00 (前一天的 date)
  # 平移 timestamp 9 小時, 讓 24:00 對齊到 session 結束 (隔天 09:00)
  # 或更直接: 把 timestamp 減 15 小時, 讓 session day 對齊 calendar day
  shifted = df.copy()
  shifted.index = shifted.index - pd.Timedelta(hours=15)  # 15:00 → 00:00
  daily = shifted.resample('1D').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'})
  daily.index = daily.index + pd.Timedelta(hours=15)  # 還原顯示 (可選)
  ```
- 或更精確：用 group by `(timestamp - 15:00 → date)` 邏輯切。
- 用戶 2026-05-04 確認此規則, 設計時策略本來就用「全日盤」(連續 30m / 5m bar 不分日夜).

## 影響範圍

- `Strategy/Online/TX/Boll_30m/boll_online.py` 的 daily EMA trend filter — **2026-05-04 v4.1 已修為 session day**, `DAILY_EMA_N 50 → 60` 為 sweep 後的補償參數. Net 差 528 TWD (0.02%), Sharpe 1.14 → 1.10 略降, MDD 228K → 253K 略增, 但時空切法現在是對的.
- `Strategy/Online/TX/RSI_Hedge/v27_simple_hedge_online.py` 沒用 daily resample (策略只用 5m intra-session bars), **不受影響**
- 其他 TX 策略凡是用 daily 視角的都需要套此規則

## 重要教訓 (v4.1 從 v4 撤回)

**「績效好」不能合理化「邏輯錯」**:
- v4 報告曾把「Boll calendar daily 績效好」當「看似 bug 是 feature」保留 calendar 切法
- v4.1 用戶指正: TX session 是 15:00~13:45 跨 calendar day, calendar 切法本來就錯, 績效好只是 artifact
- **A/B 是用來判斷「兩個都合邏輯的選項哪個績效好」, 不是「合理化錯誤邏輯」**
- 其他 case (broker_7branch 5d rolling, v7b avg cost+trail, take_profit 雙重) 仍是「兩種寫法都合邏輯, 績效決定」, 跟此處不同
