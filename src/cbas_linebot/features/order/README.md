# order — 下單（A 道）

對應流程圖節點：**A. 下單 / A-1 額度充足 / A-1-1 產生下單檔 / A-1-1-1 後台完成下單**

## 功能職責

1. 解析客戶下單需求（證券代號、買賣別、張數、價格）
2. 產生中台下單 CSV 到指定路徑（cp950 編碼）
3. 寫 `OrderLog` 稽核紀錄
4. （未來）後台標記下單完成 → push LINE 通知客戶

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `generate_order_csv` 工具 | ✅ DONE | `tools.py`；CSV 格式對 sample 逐字符匹配 |
| `get_cb_list` 工具（CB 清單）| ✅ DONE | 讀 `CBAS_LineBot.dbo.CB_Info` |
| `OrderLog` 表 | ✅ DONE | migration 001 |
| `find_by_code` helper | ✅ DONE | `repo.py` |
| Admin REST：`/api/orders` 列表 | ⚠️ 半完成 | 已在 `admin_app.py`，待搬到 `admin.py` |
| Admin REST：`/api/orders/{id}/mark-complete`（A-1-1-1）| ❌ TODO | 後台標記完成 |
| Admin UI：核准/標記完成的 dashboard | ❌ TODO | |
| 完成後 push LINE 通知客戶 | ❌ TODO | 連動 callback |

## 主要檔案

- `tools.py` — `generate_order_csv` + `get_cb_list`
- `repo.py` — `OrderLog` insert + `CB_Info` lookup
- `admin.py` — admin 訂單管理端點

## CSV 格式契約

```
身分證,證券代號,BS,張數,價格,流水號
E123567638,36913,B,8,122.65,2026050511553
END
```

- 編碼：cp950
- 檔名：`{CUSID}_{tail5}.csv`（tail5 = 當日秒數 zfill(5)）
- 流水號：YYYYMMDD + tail5

## 不做的事

- 真正下單（交給中台交易軟體與交易員）
- 風險檢查（交給後台規則）
