# quota — 詢問額度（B 道）

對應流程圖節點：**B. 詢問額度 / B-1 登記下單額度 / B-1-1 AI 輔助分類 / B-1-1-1 業務 Approve/Not / B-1-1-1-1 LINE 通知客戶結果**

## 功能職責

1. 客戶問「還有多少額度」「能不能買 N 張」 → 登記到 `Quota_Asking`
2. （未來）AI 二次分類風險/緊急度，丟到 admin dashboard
3. （未來）業務在 admin 上 Approve / Not，bot 收到結果後 push 回客戶

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `register_quota_inquiry` 工具 | ✅ DONE | INSERT `CBAS_LineBot.dbo.Quota_Asking` + `QuotaInquiryLog` |
| `Quota_Asking` 表 | ✅ DONE | migration 002 從 CBAS 同步過來 |
| Admin REST：`/api/quota-today`, `/api/quota-details`, `/api/quota-summary` | ❌ TODO | 移植 [main.py](../../../../main.py) |
| Admin REST：`/api/quota-add`, `/api/quota-delete`（手動補登/刪除）| ❌ TODO | 移植 main.py |
| Admin WebSocket：`/ws/quota`（即時更新）| ❌ TODO | 移植 main.py |
| AI 輔助分類（B-1-1）| ❌ TODO | LLM 二次分析 → 風險等級 / 急迫度 |
| 業務 Approve/Not 流程（B-1-1-1）| ❌ TODO | admin UI + DB 欄位 + LINE 回推 |

## 主要檔案

- `tools.py` — `register_quota_inquiry`
- `repo.py` — `Quota_Asking` 寫入 + `QuotaInquiryLog`
- `admin.py` — 額度 dashboard REST 端點

## 上游依賴

- `storage.db_linebot`
- `features.identity.repo`（拿 cusname）
