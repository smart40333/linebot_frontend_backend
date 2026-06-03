---
name: v7b 13:30 前用 FinLab 最後完成日, 不滾到今天
description: momentum_v7b 13:30 前 (or MSSQL 無今日 13:30 data) 跑時, today_ts = FinLab close.index[-1], 不中止也不用 datetime.now() 滾到今天
type: feedback
originSessionId: 9860a9aa-a24b-48d4-a3a6-d5d987e391e9
---
**規則** (Wayne 2026-05-05 確認):

`momentum_v7b/strategy.py main()` 處理 trade_date 的邏輯:

```python
if requested_ts > finlab_last:
    # 想跑「今天」, 看 MSSQL 13:30 是否已到位
    today_ohlcv = load_today_ohlcv(...)
    if today_ohlcv:
        # 13:30 後 → 滾到今天, append intraday
        today_ts = requested_ts
        use_intraday = True
    else:
        # 13:30 前 → fallback FinLab last (不中止)
        today_ts = finlab_last
        use_intraday = False
elif requested_ts <= finlab_last:
    # historical replay
    today_ts = requested_ts
else:
    today_ts = finlab_last  # safety
```

**禁止**:
- ❌ `if not today_ohlcv: return` 中止 (legacy bug)
- ❌ 用 `datetime.now()` 當 today_ts 滾到今天

**signal file naming**: `signals/{today_ts.strftime('%Y%m%d')}.csv`
- 5/5 11:23 跑 → `signals/20260504.csv` (FinLab last)
- 5/5 13:35 跑 → `signals/20260505.csv` (MSSQL 已有 13:30)

**stats.json 對齊**:
- data_asof = today_ts
- signal_asof = today_ts
- period_end = today_ts
- last_success.files_written 指向 `signals/{today_ts}.csv`

**Why**: Wayne 第三輪澄清 — 13:30 前不能中止, 也不能把 signal date 滾到今天 (會讓 dashboard 缺少昨日簽到的訊號, 或誤把今日當成已產生).

**How to apply**:
1. 任何 intraday strategy 寫 main() 時都要先比對 `requested_ts vs FinLab close.index[-1]`
2. 找不到 intraday data 不要 abort, fallback 到 FinLab last
3. 不要用 wall-clock 決定 signal identity

**Indicator path 重要**: `extend_indicators()` 內 EMA10/ATR20 延伸要 guard `if today_ts > yesterday`,
否則 today_ts == finlab_last 時會把已正確的 ema10[finlab_last] 覆寫成
`adj_close[finlab_last] * k + ema10[finlab_last] * (1-k)` (= 重複套用 EMA = 雙重衰減).
這個小幅 drift 會改變 `cond_momentum = adj_close > keltner_upper` 邊緣個股的 BUY/SELL 判定.
2026-05-05 實測: 修 guard 後 5/4 BUY list 從 7 檔 → 9 檔 (drop 3526/3532, add 3037/3167/4979/6274).

**stats.json runtime metadata**:
```json
"asset_class_specific": {
  "signal_file_date": "2026-05-04",
  "uses_intraday_1330": false,
  "pre_1330_fallback": true,
  "fallback_reason": "MSSQL 無今日 13:30 OHLCV; today_ts 設為 FinLab 最新完成日 = 2026-05-04"
}
```
UI 在 fallback 時顯示黃色 alert 「⏰ 13:30 前 fallback: 顯示 FinLab 最新完成日 ... 訊號」.
13:30 後跑 → uses_intraday_1330=true, 顯示綠色 alert.

**現況** (2026-05-05 11:49 跑完, 加 indicator guard):
- v7b 5/5 11:49 跑 (13:30 前) → today_ts=2026-05-04 / signal=20260504.csv ✓
- holdings 1 row (HOLD 6147), 9 BUY 不在 holdings ✓
- next_execution_time=2026-05-04 (v7b 同日進場), 不再空字串
- 全 6 策略 aggregator [OK]

---

**Update 2026-05-07: intraday coverage 必須 100%, 多重 fallback**

Wayne 規則: v7b 13:31 跑、13:45 必須執行下單, 漏抓任何 symbol = 錯失當日 BUY/SELL = 危險. 每一檔都要拿到, 抓不到要重試, 重試還抓不到要走交易所 API 補.

實作 `fetch_intraday_with_full_coverage()` (strategy.py around line 222-340):
1. SQL 撈一次 (`load_today_ohlcv`)
2. 缺 → 等 15s + retry SQL (最多 ×2)
3. 仍缺 → call TWSE MIS realtime API (`https://mis.twse.com.tw/stock/api/getStockInfo.jsp`), 同時試 `tse_X.tw|otc_X.tw` 兩個市場, batch 50 + 0.3s delay
4. 全部試過仍缺 → log unrecoverable list (let user 排查; 多半是當日停牌)

SSL caveat: cbasenv stdlib `ssl` 對 TWSE 憑證會 raise `Missing Subject Key Identifier`. TWSE MIS 是公開行情 (不傳機密), 用 `ssl.CERT_NONE + check_hostname=False` 跳過 verify 是安全可接受的.

Stats schema 新增:
```json
"intraday_fill_sources": {
  "mssql_initial": 478,
  "mssql_retry": 12,
  "twse_mis": 17,
  "unrecoverable_count": 0,
  "unrecoverable_symbols": [],
  "final_coverage": 1.0
}
```

Warning 文字也改 (`coverage<100%` 才 warn, 不再用舊 0.95 軟門檻):
`runtime_mode=mssql_1330_intraday coverage=99.4% (SQL=478+12retry, TWSE_MIS=17); unrecoverable=2 檔: 1234, 5678`

Volume 換算: TWSE MIS `v` 是 累計成交張數, ×1000 對齊 FinLab/wtOHLC 的 股 convention.
