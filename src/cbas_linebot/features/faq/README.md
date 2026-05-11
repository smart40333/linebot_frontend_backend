# faq — 其他問題 / 知識庫（D 道）

對應流程圖節點：**D. 其他問題 / D-1 搜尋 CBAS 問題並送至資料庫 / D-1-1-1 回覆轉接人工**

## 功能職責

1. FAQ 語意搜尋（cbas_qa.pptx 灌入的 18 條知識）
2. 歷史對話語意搜尋（1890 個客戶的 ~93k 則 User 訊息 embeddings）
3. 高分匹配 → bot 直接回答；低分 → handoff
4. （未來）miner / qa_generator 把未解的問題轉成 KnowledgeDraft，admin 審核後晉升 Knowledge

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `search_faq` 工具 | ✅ DONE | OpenAI text-embedding-3-small + numpy 預配置矩陣 |
| `search_history` 工具 | ✅ DONE | 同上，繞開 BLAS DLL 衝突採 element-wise dot |
| FAQ 表 + 18 條入庫 | ✅ DONE | `learning/ingest_faq.py` |
| History 表 + 1754 檔 / 459k 列入庫 | ✅ DONE | `learning/ingest_history.py` |
| Embedding 快取（warm 後 <1s）| ✅ DONE | `tools.py` 模組級快取 |
| KnowledgeDraft / Knowledge 表 | ✅ DONE schema | migration 001，但流程未實作 |
| miner（找未解案例）| ❌ TODO | features/learning |
| qa_generator（產草稿）| ❌ TODO | features/learning |
| Admin：草稿審核 UI | ❌ TODO | |
| Admin：批准後寫入 Knowledge | ❌ TODO | |

## 主要檔案

- `tools.py` — `search_faq` + `search_history` + 矩陣快取
- `repo.py` — `FAQ` / `History` / `KnowledgeDraft` / `Knowledge` 存取
- `admin.py` — 知識管理 REST

## 設計筆記

- 第一次呼叫會做 cold load（History ~75 秒），可改成 bot 啟動時預熱
- BLAS DLL 衝突的 workaround 不能拿掉（Python 3.14 + numpy 2.3 + Windows conda 議題）
