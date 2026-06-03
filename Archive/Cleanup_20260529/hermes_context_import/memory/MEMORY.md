# User
- [使用者姓名](user_name.md) — Wayne; 不要叫 Ethan (Hermes audit 文件用詞錯誤, 不要沿用)

# Work attitude (cross-cutting)
- [實事求是不馬虎](feedback_no_shortcuts_be_rigorous.md) — 對照測試/敏感度分析一律抓真實資料, 不能用 NaN/median/「懶得查」捷徑省事, CB 投標差 1 元 = 170 萬

# Strategy
- [Unified Dashboard (Phase 4 done)](project_unified_dashboard.md) — Strategy/Online/Dashboard/, auto-discovery + contract v1, 6 策略已對齊 production v4.1; 加新策略只要建資料夾
- [v2 weight 是 per-slot 倍率不是 fraction](feedback_v2_weight_unit_per_slot.md) — broker_branch_v2 dashboard 寫 outputs 要 / TOP_N, 否則金額 *10
- [Dashboard 可調資本 + 固定金額績效](project_dashboard_user_capital_sync.md) — combined.html 拖動「資本(萬)」即時更新所有頁面顯示金額; 績效用 trades 固定金額累加, 不用 CAGR (自營交易員模型)
- [4 股票策略統一 close.index[-1] 為資料日](feedback_stock_strategy_data_date_rule.md) — 不用 broker_transactions/wall-clock; 訊號日 = close 最後日的下一個 BDay
- [Dashboard holdings 是「目前策略持倉」執行訊號前](feedback_dashboard_position_semantics.md) — 只放 HOLD; 不放今日 BUY/SELL; UI 標「目前策略持倉（執行今日訊號前）」; 不做 broker reconciliation
- [v7b 13:30 前用 FinLab 最後完成日](feedback_v7b_pre1330_signal_fallback.md) — momentum_v7b 13:30 前不中止, 不滾到今天; today_ts = FinLab close.index[-1]; signal file 用 yesterday date
- [合併績效要 mark-to-market 不要 closed-trade](feedback_combined_mark_to_market.md) — combined.html 用 daily MTM cum P&L (含未實現浮動), 不只 trades exit-date 累積
- [v7b MSSQL credential 用 env var](feedback_v7b_credential_env_var.md) — DASHBOARD_MSSQL_CONN env 注入; lazy resolve; 不寫進 stats / git; 缺值 fail fast 但不印 conn string
- [線上策略系統 (4策略+combined)](project_strategy_online_system.md) — FCB 換股 + 60MA 濾網 + Action 邏輯, 完整文件在 Strategy/Online/CLAUDE.md
- [台積電 v8 高低控策略](project_strategy_tsmc_v8.md) — 雙倉L1X/H1X W2+trail10%，報酬/MDD 8.38x，通過permutation test
- [HL_Expected 策略定版](project_strategy_mc_hl_expected.md) — MC 台指空單，在 Strategy/MC/HL_Expected/，7年+1.57M每年正
- [換股策略測試結案](project_strategy_swap_study.md) — laowang+v7b 換股/頻率優化測試完畢，都保留原版
- [Boll_30m_LO_MTF_SL2 線上版](project_strategy_boll_30m_online.md) — TWF 30m Boll squeeze long-only, 全天24h, Strategy/TWF_TA_Backtest/Online/, Task Scheduler 30 分觸發
- [Boll_30m bb_n=20 過擬合三重檢測](project_strategy_boll_30m_overfit_test.md) — permutation p=0.000, 4-scheme OOS 證明 bb_n=20 真結構性，不需改
- [Broker TOP N bug](feedback_strategy_broker_top_n_bug.md) — TOP N 限制要在進場時做, 不要事後截斷 pos, 會有幽靈持倉
- [Signal CSV 與 combined_performance](feedback_strategy_signal_csv_date.md) — 盤後策略用 data+1交易日, v7b 用 datetime.now(), combined 是統一入口
- [MC PowerLanguage 回測坑](feedback_strategy_mc_powerlanguage_gotchas.md) — 5min右標/setstoploss PerPosition/成本算法，Python對MC必查
- [上線版策略腳本盡量單檔](feedback_strategy_script_consolidation.md) — Online/排程型避免多層 import 鏈，整併成 1~2 個獨立單檔
- [Online partial bar + pending order 兩坑](feedback_strategy_online_partial_bar_and_pending_order.md) — resample 要過濾 <= now()、state 要 pending_action 模型
- [FinLab sim 自動 shift 慣例](feedback_strategy_online_execution_timing.md) — sim(open)/sim(close)都自動延後1天, laowang 沒shift才正確, 7branch/v2 多shift是雙重延遲bug; v2 hedge=替代配置, v7b 用股期13:45同日close
- [broker_7branch records-rolling 看似 bug 實是 feature](feedback_broker_7branch_records_rolling_is_feature.md) — 不要把 records-rolling 改成 days-rolling, 修正後 CAGR 32.28%→18.44% 慘跌13.85pp, alpha 來自 smart money persistence
- [finlab 新版提示直接升級](feedback_finlab_auto_update.md) — console 出現升級提示直接 pip upgrade, 不用問; 升級後比對新舊版差異 + 重跑策略確認結果一致
- [TX session day 規則](feedback_tx_session_day_rule.md) — TX 一個 trading day = 15:00(今) ~ 13:45(明), 算 daily OHLC/EMA 不能直接 calendar resample, 要平移 15 小時; Boll_30m v4.1 已修 session day + EMA60; 「績效好」不能合理化「邏輯錯」
- [Strategy/Online + A/B 一律用 cbasenv 絕對路徑](feedback_python_env_cbasenv.md) — 用 D:\miniconda3\envs\cbasenv\python.exe, 不要用 PowerShell 預設 python (解析到系統 Python). production 用 cbasenv, A/B 跟 production 必須一致.

# CB Auction
- [CB 競拍 v9 定版](project_cb_auction_v9.md) — 純 XGBoost + AI regime, OOS MAE 4.27, 在 D:\Claude_Code\Auction_Prediction\
- [CB 投標決策流程](feedback_cb_auction_workflow.md) — 用戶 12-13 點提供股價+大盤, 我跑 v9 給投標建議

# Monitor
- [Monitor Dashboard](project_monitor_dashboard.md) — 121 & 190 兩台機器排程監控, alerts via Line Bot

# Indicator (cross-cutting)
- [高低控計算規則](feedback_indicator_control_lines.md) — 用最高最低價算控制線，交易判斷用收盤價比較，周控每天即時更新

# Backtest (cross-cutting)
- [絕對金額報酬法](feedback_backtest_fixed_capital_return.md) — 策略績效用固定金額投入（每次1000萬），不用複利CAGR

# Data Reference
- [TAIEX index data](reference_data_taiex_index.md) — Use taiex_total_index for market index, not benchmark_return

# Tools / AI Agents
- [Hermes-Agent 安裝](project_hermes_agent.md) — WSL2+Ubuntu+Telegram bot 在公司電腦, 完整筆記在 d:\Claude_Code\Hermes\SETUP_NOTES.md
