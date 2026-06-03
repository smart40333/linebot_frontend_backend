---
name: 上線版策略要避免 partial bar 與 next-bar fill 兩個坑
description: 即時策略 runner 從歷史資料 resample 到目標 TF 時的兩個必修點
type: feedback
originSessionId: fed265cd-bd98-4b15-a976-c59799e44c84
---
部署即時/排程型策略時，runner 重 resample 高頻資料到目標 TF（30m / 1D），有兩個常見必修：

1. **Partial bar 過濾**：`resample(label="right", closed="right")` 會把當下還在形成的 bar 保留下來（只裝了部分分鐘的 fake bar）。一定要過濾 `out.loc[out.index <= datetime.now()]`，否則訊號會用未完成 bar 觸發。Codex 在 Boll Online 抓到這個 bug：16:06 跑時看到 16:30 bar 只有 6 分鐘資料。

2. **Pending order 模型**：策略約定「signal at bar t close, fill at bar t+1 open」，live state 不能在 signal 那根 bar 就 set position=1 / entry_px=close[t] / stop_px=close[t]−SL×ATR。要改成：signal 那根記 `pending_action` + `pending_atr`，下一根 bar 的 open 才真正 fill 並算 stop。否則 stop 與回測不一致，會多開或漏開 SL。

Why: Codex adversarial review 在 `Strategy/TWF_TA_Backtest/Online/boll_online.py` 抓到這兩個坑，是真 bug。修在 commit 後狀態機跟 backtest 對齊。
How to apply: 寫任何 Online/排程型策略 runner 時，這兩件事在 review checklist 上必查；資料 resample 階段加 `<= now` 過濾、state 機器要有 `pending_action / pending_atr` 欄位。
