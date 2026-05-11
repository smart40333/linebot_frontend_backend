# learning — 學習迴路（資料管線 + 自我改進）

不直接對應某條泳道，是讓系統「越用越聰明」的機制。

## 功能職責

1. 把 `learning_material/` 的素材灌進庫（FAQ / 歷史對話）
2. （未來）miner：掃 `Task / MessageLog / ToolCallLog`，找未解的、被 handoff 的、低 confidence 的個案
3. （未來）qa_generator：用 LLM 把 cluster 寫成 KnowledgeDraft
4. （未來）每日定時跑

## 狀態

| 子功能 | 狀態 | 備註 |
|---|---|---|
| `ingest_faq.py`（pptx → FAQ）| ✅ DONE | 18 條已入庫 |
| `ingest_history.py`（chats → History + embeddings）| ✅ DONE | 1754 檔 / 459k 列已入庫，93k 帶 embedding |
| 一次連線 + fast_executemany + resume | ✅ DONE | |
| utf-8 stdout（避免 cp950 印中文崩潰）| ✅ DONE | |
| `miner.py`（找未解案例）| ❌ TODO | |
| `qa_generator.py`（產草稿）| ❌ TODO | |
| 排程器跑 miner | ❌ TODO | |

## 主要檔案

- `ingest_faq.py` — pptx 切片 + embedding + insert
- `ingest_history.py` — CSV 串流 + 預配置 numpy + insert
- `miner.py`（TODO）— 規則：role=tool_call AND result.handoff / search_faq score<0.6 連 3 次 / etc.
- `qa_generator.py`（TODO）— LLM 產 `(title, category, proposed_q, proposed_a, risk_level)` → `KnowledgeDraft`
