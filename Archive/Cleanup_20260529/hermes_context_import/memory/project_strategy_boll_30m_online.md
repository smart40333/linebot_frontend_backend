---
name: Boll_30m_LO_MTF_SL2 線上版
description: TWF 30m Bollinger squeeze long-only 策略上線設定（全天運行 + 30 分排程）
type: project
originSessionId: fed265cd-bd98-4b15-a976-c59799e44c84
---
策略：Bollinger 30m squeeze breakout + Daily-EMA50 MTF + ATR(14)×2 stop，long-only，全天運行（日盤+夜盤都會觸發）。

**位置**：`D:\Claude_Code\Strategy\TWF_TA_Backtest\Online\`
- `boll_online.py` 單檔包含 SQL 同步、訊號、回測、Dashboard、Windows 通知
- `setup_scheduler.bat`（要管理員權限）註冊 Windows Task Scheduler 每 30 分鐘觸發
- `signals.txt` 訊號 log（datetime, symbol, action, position, atprice）
- `state.json` 持倉狀態跨次記憶
- `dashboard.html` 兩 tab：績效圖表 / 即時訊號（每 60s 自動 reload）

**SQL 資料源**：
- 近月: `TradeStockFuture.p08` 用 `prod_id_s LIKE 'TXF%' AND prod_kind='I'` + `end_date >= today` 取首筆 → 即近月（end_date 是第三週三）
- 分 K: `TradeStock.wtOHLC`，欄位 `DataDate(YYYYMMDD), DataTime(HHMMSS), Symbol, OpenPrice, HighPrice, LowPrice, ClosePrice, Volume`

**驗證視窗**：`START_DATE = "2018-01-01"` 對齊 IS/OOS 驗證範圍。

**訊號 atprice 暫用該 bar 收盤**（IT 接單後再回填實際 fill = 下一根開盤）。

**績效（2018+, no rollover）**：trades 340, PF 2.09, NTD 2.38M, MDD 230k, R/MDD **10.35**（Daily 邊界敏感度測試 R/MDD 7.3~10.4）。

**狀態（2026-04-29）：PAPER TRADE 階段啟動**
- Windows Task Scheduler 每 30 分鐘觸發（job name: `Boll_30m_Online`，enabled）
- signals.txt 產出供人工檢視，**尚未接 IT 自動下單**
- atprice 為訊號 bar 收盤（placeholder），實際 fill = 下根 30m bar 開盤
- Dashboard 上有黃色 "🧪 PAPER TRADE" 橫幅提醒

**已完成的關鍵修正**：
1. resample 過濾未完成 partial bar（`out.loc[index <= now]`）
2. Pending-order 狀態機（signal at t close, fill at t+1 open）
3. signals.txt 自動去重（防 crash 重跑重複下單）+ 每 bar 存 state
4. Bollinger ddof=0、Daily EMA 不重複 shift（對齊原 dashboard_boll）

**過擬合三重檢測結論**：bb_n=20 是真結構性參數（permutation p=0.000，4-scheme OOS 全勝 walk-forward）。

Why: 用戶要 24/7 即時訊號 + dashboard，已淘汰 rollover 處理（測試過影響微乎其微）。
How to apply: 用戶提到 Boll 30m / 上線版 / signals.txt 等，直接到此資料夾操作；新增訊號類型或調參只改這一檔。Paper trade 期間若用戶問狀態或績效，先看 dashboard / state.json / signals.txt 三個檔。
