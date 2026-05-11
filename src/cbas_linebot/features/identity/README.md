# identity — 開戶 / 身分綁定（C 道）

對應流程圖節點：**C. 開戶 / C-1 判斷是否已開戶 / C-1-2 已開戶 / C-1-3 未開戶 → 比對 AS400**

## 功能職責

1. 把 LINE userId 對應到 CBAS 的 CUSID
2. 偵測客戶送來的訊息是否為「身分驗證」（姓名 + Email），自動比對 + 綁定
3. 比對失敗 → 暫存 `Pending_Identify`，等 admin 人工處理
4. （未來）未綁定且 LineID 表查無 → 比對 AS400 客戶資料

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `resolve_customer` 工具（line_id → CUSID）| ✅ DONE | `tools.py`，讀 `CBAS_LineBot.dbo.LineID` |
| `verify_identity` 工具（姓名+Email 自動綁定）| ✅ DONE | `tools.py`，找到 1 筆未綁的 (CUSNAME, Email) → 自動 UPDATE LineID；否則 INSERT Pending_Identify |
| `Pending_Identify` 表 | ✅ DONE | migration 003 |
| Admin REST：`/api/identity/{search,bind,unbind,pending,push-prefs}` | ✅ DONE | `admin.py` |
| Admin: 未綁定客戶即時清單（WebSocket）| ✅ DONE | in-memory ring + `/ws/dashboard` broadcast |
| AS400 同步（C-1-3）| ✅ DONE | `sync.py` MERGE FSPCS0M(CBASCODE=Y)；保留現有 LineID 綁定 |
| 每日 17:00 自動經辦排程（C-1-3-2-1）| ✅ DONE | `scheduler.py` APScheduler cron Asia/Taipei；admin_app lifespan 自動啟動 |
| 手動同步觸發 | ✅ DONE | `POST /api/identity/sync-now` + dashboard `⇅` 按鈕 |

## 主要檔案

- `tools.py` — `resolve_customer`（DONE）+ `verify_identity`（stub）
- `repo.py` — LineID 表查詢、Pending_Identify CRUD
- `admin.py` — admin REST 端點

## 上游依賴

- `storage.db_linebot`
- `storage.db_as400`（未來）

## 觸發順序

orchestrator 進來時先呼叫 `resolve_customer`；若 `bound=false`，agent 會被 prompt 引導去呼叫 `verify_identity`。
