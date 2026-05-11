# trade_lookup — 委託 / 成交查詢（E 道）

對應流程圖節點：**E. 委託/成交查詢 / E-1 搜尋客戶 / E-1-1 結算回報內容 / E-1-1-1 LINE 回報委託/成交**

## 狀態

⚠️ **暫不實作**。

> 已經有另一個 script 是專門搜尋資料庫與客戶身分做比對然後推播的，所以這個可以先忽略不做，之後其他系統做好我們再來接上。

## 整合計畫（之後）

- 那支既有 script 寫進 `OrderLog` / 自己一張表 / Push API 任一
- 此 feature 只需要：
  - 從既有 script 接收事件（webhook / queue / DB watch）
  - 透過 `line_client.push_text` 推給對應客戶
- 不需要 agent tool（不是客戶主動問，是系統推播）

## 主要檔案（未來）

- `pusher.py` — 收到事件 → 找 LineID → push
- `tools.py` — 若決定也讓客戶主動問「我今天有什麼委託」才需要

## 待你之後告訴我

- 那支 script 在哪？輸出格式？觸發機制？
