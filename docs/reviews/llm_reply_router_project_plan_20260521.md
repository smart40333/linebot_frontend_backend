# LLM Reply / RAG Semantic Router Review Project

Generated: 2026-05-21
Owner note source: `docs/reviews/cleanup_audit_owner_decisions_20260521.md` B2 / Owner Free-form Notes

## Why this exists

Wayne 指出目前 LLM 認知能力與 RAG 分類能力明顯偏弱，尤其需要能依上下文正確分辨：

A. 是否為下單
B. 是否為身份驗證
C. 是否為詢問交割內容
D. 是否為疑難雜症 / FAQ / system help

這個工作應獨立成一個 LLM 回覆 / semantic routing 專案，再與主專案 CBAS LineBot 銜接；不要把主 webhook、下單、身份綁定流程繼續塞進單一 generic GPT-4o prompt tuning。

## Current production boundary after cleanup

主 CBAS LineBot 先維持 deterministic safety gates：

- identity binding：只有出現真實 email address 的訊息才進入身份驗證判斷；純 name-only 或 literal `email` 單字不啟動綁定。
- order：下單語意先走 deterministic order gates / normalizers，避免 stale pending state 污染。
- FAQ / system-help：silent LLM drafts 只記為 `system` audit row，不再當成真實 `assistant` customer reply，避免污染 FAQ learning。
- customer push：order / FAQ auto replies 目前 Admin-only；LINE customer-facing push 仍限身份驗證流程與人工/系統明確核准流程。

## Open design questions

1. OA web / 人工客服真實回覆來源
   - 目前 LINE OA Manager / OA web 人工回覆不一定會進 webhook。
   - 因此 MessageLog 裡的 `assistant` 不應自動等同真人客服回覆。
   - 若要學習人工回覆，需要：
     - OA chat export ingestion，或
     - 將人工回覆搬到 Admin console 發送，讓系統能記錄 pushed_to_line=true。

2. Router output schema

建議新 router 使用 structured output，例如：

```json
{
  "intent": "order|identity|settlement|quota|faq|system_help|unclear",
  "confidence": "high|medium|low",
  "needs_context": true,
  "entities": {
    "security_code": "",
    "security_name": "",
    "bs": "B|S|",
    "quantity": 0,
    "price": 0,
    "name": "",
    "email": ""
  },
  "route_reason": "",
  "safe_to_auto_reply": false,
  "requires_human_review": true
}
```

3. Evaluation set

建立一份 gold set，至少覆蓋：

- 下單完整句
- 下單缺價格/張數
- stale pending 下的新下單
- 改價
- 身份驗證完整 name+email
- email-only / literal email question
- 純 name-only greeting，不應綁定
- 交割款 / 扣款 / T+2 / 違約交割
- FAQ / system help
- greeting / acknowledgement / unclear

4. Integration pattern

主 LineBot 不直接相信 router 產生 side effects。

Router 只做：

- classify
- extract slots
- reason/audit

主系統仍負責：

- DB binding lookup
- order state machine
- CSV generation
- push/no-push policy
- Admin audit
- handoff

## Proposed phases

### Phase 1 — Read-only evaluation harness

- 從 MessageLog / exported chats 建立 redacted sample set。
- 人工標註 gold labels。
- 跑現有 classifier 與候選 structured-output router。
- 輸出 confusion matrix：order / identity / settlement / FAQ / unclear。

### Phase 2 — Standalone router module

- 新增獨立 module / package，不直接替換 production webhook。
- 僅提供 pure function：`route_message(context, text) -> RouterResult`。
- 所有輸入輸出落 audit log。

### Phase 3 — Shadow mode

- production 仍使用現有 deterministic gates。
- 新 router 只 shadow-run，結果寫 log，不影響客戶或 Admin 行為。
- 累積錯誤案例。

### Phase 4 — Controlled adoption

- 只針對低風險 FAQ / system_help routing 接入。
- 下單與身份驗證仍由 deterministic gates 優先。
- 若 router 與 deterministic gate 衝突，以 deterministic gate 為準。

## Owner decision needed later

```text
Decision:
Notes:
Priority:
```
