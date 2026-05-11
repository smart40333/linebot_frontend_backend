# settlement — 結算 / 交割款轉送（橫跨 D 道處理 + 結算後台）

對應流程圖節點：**交割款 / D-1（轉人工部分）/ E-1-1 結算回報內容**

## 功能職責

1. 客戶問交割款 → 不查資料庫，直接轉送結算後台 Teams 群組
2. 同樣的 relay 機制可以處理 D 道（其他問題）裡需要轉後台的場景
3. 結算部處理完透過 callback push 回客戶

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `relay_to_teams` 工具 | ✅ DONE | 寫 SettlementRelay + POST teams_relay_url |
| `SettlementRelay` 表 | ✅ DONE | migration 001 |
| Teams Power Automate URL | ⚠️ 已知（在 105070 monitor）| 待加進 `.env` |
| Admin REST：`/api/relays`（已存在）| ✅ DONE | `admin_app.py`，待搬到 `admin.py` |
| 結算部處理完成 callback（→ push 客戶）| ❌ TODO | `callback.py` |
| 整合到 admin dashboard 顯示 pending relays | ❌ TODO | |

## 主要檔案

- `tools.py` — `relay_to_teams`
- `repo.py` — `SettlementRelay` CRUD
- `admin.py` — relay 列表 / 狀態查詢
- `callback.py` — （TODO）結算部完成回調

## URL 共用策略

105070 monitor 用的 webhook 也是 Power Automate；可以共用同一個 URL 把 settlement 詢問送到同個結算部群組（payload 裡帶 category 區分）。
