---
name: 上線版策略腳本盡量單檔
description: 部署型/排程型策略腳本要避免多層 import 鏈，整併成單檔
type: feedback
originSessionId: fed265cd-bd98-4b15-a976-c59799e44c84
---
部署到生產（排程跑、線上跑）的策略腳本，**避免「腳本 A import B import C」的鏈**，整併成 1~2 個獨立單檔。回測探索期可以拆模組（indicator/strategy/backtest/dashboard），但定版後上線就合併。

Why: 用戶明確指示「不需要有一個腳本 import 另一個腳本 再 import 另一個腳本」。Online 部署需要排程獨立執行、debug 直接看一檔、改參數不需追多層依賴。
How to apply: 看到 user 提到「Online」「上線」「排程」「即時訊號」相關工作，直接合併成單檔 .py（資料 IO + 訊號 + 回測 + Dashboard 全包）。Strategy/Online/momentum_v7b_live.py、Strategy/TSMC/tsmc_v8_online_dashboard.py 是參考範例。對應 `Strategy/TWF_TA_Backtest/Online/boll_online.py` 也是這種寫法。
