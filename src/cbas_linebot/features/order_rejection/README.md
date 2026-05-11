# order_rejection — 額度不足 / 105070 處置股（A-2 道）

對應流程圖節點：**A-2 額度不足 / A-2-1 搜尋 AS400 應撥解資料 / A-2-2 通知結算部 / A-2-2-1 結算部處理完成**

## 功能職責

當下單被中台打回（`CBAS.dbo.RPT_Monitor.委託狀態` 含 `[105070]`），自動通知 105070 Teams 群組，由結算部接手處理；處理完後 push 回客戶。

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| 105070 偵測 + Teams 通知 | ✅ EXTERNAL | 已存在於 [`PSC_Competition/105070/cbas_monitor_105070.py`](file:///D:/Claude_Code/PSC_Competition/105070/cbas_monitor_105070.py) |
| 結算部處理完成 callback endpoint（A-2-2-1）| ❌ TODO | `callback.py` |
| 處理完成 → 自動 push LINE 給客戶（B-1-1-1-1）| ❌ TODO | 從 OrderLog 找回 line_id 後 `line_client.push_text` |
| 整合到本 repo 的 monitor / 排程器 | ❌ TODO | 是否內化還是維持外部腳本？待決策 |

## 主要檔案

- `monitor.py` — （TODO）若決定內化才需要實作
- `callback.py` — 結算部處理完 ping 我們的 endpoint，這裡負責 push LINE
- `README.md` — 本檔

## 上游依賴

- 既有 `PSC_Competition/105070/cbas_monitor_105070.py`（外部，不要動）
- 透過 `integrations.teams_client` 共用 Power Automate URL（建議把該 URL 移到 `.env`）
- `integrations.line_client.push_text`
- `storage.repos.order_log`（找回 line_id）

## 設計決策待定

1. 105070 monitor 留外部 vs 搬進來？建議留外部，本 feature 只實作 callback
2. callback endpoint 路徑：`/internal/order-rejection/{order_log_id}/resolved`
3. 認證：暫定共享 secret header
