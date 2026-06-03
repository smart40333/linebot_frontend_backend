---
name: 4 個股票策略統一以 close.index[-1] 為資料日
description: Dashboard mirror 的 4 個股票策略 (broker_7branch / v2 / momentum_v7b / laowang_e1e21) 都用 FinLab close.index[-1] 當資料日, 不用 broker_transactions / wall-clock now()
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
4 個股票策略對「資料日 → 訊號日」的口徑必須一致 (2026-05-05 統一):

**規則**:
- `last_data_date = close.index[-1]` (FinLab 收盤價最後一筆)
- `next_trade_date = close.index[next_idx after last_data_date]`
- signals/{YYYYMMDD}.csv 檔名 = next_trade_date (= 隔日進場)
- v7b 是例外: 同日 13:30 後當日進場, 檔名 = today_ts (= 資料日)

**為什麼不能用其他基準**:
- `daily['date'].max()` (broker_transactions): broker 資料可能滯後 close 1~2 天, 用 broker 最後日當基準會把訊號日推到「今天」(已過去), 應推到 close 最後日的下一個 BDay.
- `dp.index[-1]` (broker pivot 最後): 同上問題.
- `datetime.now()` (wall-clock): wrapper / scheduler 傳歷史 trade_date 時, 檔名會錯位 (執行時間 ≠ 資料日).

**Why**: 用戶 2026-05-05 明確指示「我們是要以真實交易日做交易, 判斷數據依據完, 假設盤後發生進場資訊, 那應該是明日進場」. 用 broker date 不合邏輯.

**How to apply**:
- 加新股票策略時, 在 main() 取 `close.index[-1]` 當 last_data_date
- 計算 next_trade_date 用 `close.index.get_indexer([last_data_date])[0] + 1`
- 訊號檔名 = next_trade_date.strftime('%Y%m%d')
- stats.json 寫:
  - `data_asof` = last_data_date
  - `signal_asof` = last_data_date
  - `next_execution_time` = next_trade_date
- 若 broker 資料 vs close 不同步, console 印「broker last vs close last」提示 (不影響 signal_date)

**現況** (2026-05-05 跑完):
- broker_7branch: data_asof=2026-05-04, latest_sig=20260505.csv ✓
- broker_branch_v2: data_asof=2026-05-04, latest_sig=20260505.csv ✓
- momentum_v7b: data_asof=2026-05-04, latest_sig=20260504.csv (同日 13:30 進場) ✓
- laowang_e1e21: data_asof=2026-05-04, latest_sig=20260505.csv ✓
