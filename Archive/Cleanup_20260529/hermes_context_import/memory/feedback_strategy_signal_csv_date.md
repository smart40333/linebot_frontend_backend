---
name: Signal CSV 檔名日期邏輯與 combined_performance 執行流程
description: 盤後策略用 finlab 最後資料日+1交易日命名，v7b 用 datetime.now()；combined_performance 是統一入口
type: feedback
originSessionId: 6638f9a7-ace9-43c2-a831-9db982b568d1
---
## combined_performance.py 使用方式

用戶會在兩個時間點跑 combined_performance：
1. **盤中 (~13:15)**：看 v7b 今天收盤要進場什麼 + 另外三個策略今天開盤要買賣什麼
2. **盤後 (~22:00) 或隔天開盤前**：看另外三個策略明天要買賣什麼 + v7b 今天收盤決策紀錄

## Signal CSV 檔名日期

**盤後策略**（broker_7branch, broker_branch_v2, laowang_e1e21）：
- 檔名日期 = finlab 資料最後一天 (T) 的下一個交易日 (T+1)
- 邏輯：查 close.index 找下一個交易日，若超出範圍則用 `+ BDay(1)`
- 代表「基於 T 日收盤資料，T+1 日開盤進場」
- 不可用 `datetime.now()`，因為盤後跑時 finlab 可能已更新到當天，會導致檔名 = 資料日而非進場日

**即時策略**（momentum_v7b）：
- 檔名日期 = `datetime.now()`（在 output_signal_csv 裡）
- 訊號是基於當天即時/收盤價的決策，檔名 = 當天

## v7b 資料來源邏輯

獨立跑 `main()` 時：必定查 MSSQL 即時報價，沒資料就中止。

combined_performance 的 `run_momentum_v7b()` 時，依序嘗試：
1. finlab 已含今日收盤 → 直接用（不需 MSSQL）
2. finlab 沒有 → 查 MSSQL → 有就追加（盤中 13:15 或盤後 MSSQL 有 13:30 資料都可用）
3. MSSQL 也沒有 → 用 finlab 歷史最後一天

## BUY/SELL/HOLD 判斷 (Action 欄)

**規則**: 完全只看資料 (last_date), **不可**用 real-time today
- BUY:  entry_dt == last_date  (訊號在最後一天 → signal_date 開盤要買)
- SELL: exit_date == last_date (訊號在最後一天 → signal_date 開盤要賣)
- HOLD: entry_dt < last_date   (已持有, 不需動作)

**設計理念**: dashboard 反映「資料推導的下一筆動作」, 不關心使用者實際執行了沒.

**情境驗證** (假設今天 4/27 Mon, 上一個交易日 4/24 Fri):
- 4/24 12:00 (盤中, 4/24 資料未出): last_date=4/23, signal_date=4/24, 顯示 4/24 開盤該買賣的
- 4/24 17:00 (盤後, 4/24 資料出): last_date=4/24, signal_date=4/27, 顯示 4/27 開盤該買賣的
- 4/27 09:00 (Mon 開盤, 4/27 資料未出): last_date=4/24, signal_date=4/27, 顯示 4/27 該買賣的
- 4/27 14:00 (Mon 收盤後, 4/27 資料未出): 同上, 仍顯示 4/27 該買賣的
- 4/27 22:00 (4/27 資料出): last_date=4/27, signal_date=4/28, 顯示 4/28 該買賣的

**Why:** 用 real-time today 過濾會出 bug. 例如 4/27 14:00 跑時若用 today 過濾, 會把 4/27 該執行的 SELL 過濾掉(認為 trade_date <= today=已執行), 但其實使用者可能還沒看 dashboard, 會錯過訊號.
**How to apply:** 任何盤後策略的 signal CSV, Action 判斷只用 entry_dt vs last_date, 不引入 datetime.now().

## 獨立 script vs combined 一致性要求

各策略的獨立 .py 和 combined_performance.py 裡的 runner，signal CSV 檔名邏輯必須一致：
- broker_7branch / broker_branch_v2 / laowang_e1e21：透過 load_module 執行模組層級程式碼，天然一致
- momentum_v7b：combined runner 呼叫 output_signal_csv（同一函數），檔名邏輯一致

**Why:** 用戶只跑 combined_performance.py 一個檔就要能產出所有策略的 signal CSV + 合併績效 + dashboard。不需要再個別跑每個策略。

**How to apply:** 新增策略時，(1) 盤後策略檔名用 close.index[-1]+1交易日，(2) 即時策略檔名用 datetime.now()，(3) 在 combined_performance 加 runner 和 STRATEGIES entry，(4) 確認獨立跑和 combined 跑產出的 CSV 檔名一致。
