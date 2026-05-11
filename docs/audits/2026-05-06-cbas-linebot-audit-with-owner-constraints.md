# CBAS LINE Bot Audit — Owner Constraints Incorporated

Date: 2026-05-06
Project: `D:\Claude_Code\Hermes\LineBot`
Scope: Review of current `.md` design notes, architecture, core code flow, and business-logic alignment for the CBAS LINE Bot refactor.
Ignored: old Word manual (`CBAS_LineBot_操作手冊.docx`) per owner instruction.

---

## 1. Executive Summary

Current implementation direction is broadly correct: the system is moving away from a stateless single-message OpenAI bot and toward a controlled financial-service workflow:

```text
LINE Webhook
  -> Orchestrator
  -> LLM intent classification / slot extraction
  -> Deterministic router
  -> Feature handlers
  -> DB audit / task state / logs
  -> LINE push or internal handoff
```

The core direction remains aligned with the original plan:

- LLM is used for understanding, classification, and drafting.
- Python business logic remains responsible for decisions and side effects.
- Order messages generate CSV for the middle-office trading system; LLM does not directly place orders.
- Settlement-money questions are routed to human settlement staff.
- FAQ / self-learning should be approval-based before becoming official knowledge.

However, several items must be corrected before production-like usage, especially around order idempotency, CSV uniqueness, order validation, FAQ approval flow, settlement relay confirmation, and multi-turn state handling.

Owner-provided clarifications in this audit supersede some earlier risk classifications, especially for Admin network exposure and order reply behavior.

---

## 2. Owner Clarifications Incorporated

### 2.1 Admin backend network security is not a primary concern for this phase

Owner clarification:

- Admin backend is only for enterprise intranet usage.
- Users are nearby internal colleagues.
- IP will be an internal LAN IP, not public internet.

Updated audit position:

- Admin internet exposure is no longer treated as a P0 external-network blocker.
- Still recommended as internal hygiene, but not required to block current development:
  - Keep Admin bound to internal IP only.
  - Do not expose Admin through Cloudflare tunnel or public reverse proxy.
  - Consider a simple internal shared password/token later if usage broadens.

Reclassified:

```text
Before: P0 security blocker
Now: P2 internal control / future hardening
```

### 2.2 Order CSV generation should not send customer reply text

Owner clarification:

- After order CSV is generated, this bot does not need to reply to customer.
- Another system already catches order / execution reports and pushes customer notifications.

Updated audit position:

- The previous concern about wording such as 「已收到您的委託」 should be resolved by removing customer-facing order-success text entirely.
- Order handler should generate CSV + write OrderLog + internal audit only.
- Customer-facing order / execution status should remain the responsibility of the existing middle-office notification system.

Required behavior:

```text
If order intent is complete and validated:
  1. Generate CSV atomically.
  2. Write OrderLog.
  3. Do not send LINE success reply from this bot.
  4. Let existing委託/成交回報系統 push customer status.
```

Exception:

- If order fields are missing, ambiguous, or invalid, the bot may ask follow-up questions.
- If CSV generation fails, the system should log and alert internal staff; customer reply policy should be decided separately.

### 2.3 Chat history is training material only, not a direct answer source

Owner clarification:

- Chat history is only for LLM learning / training.
- The system must not answer FAQ by searching chat history directly.
- During training phase, AI FAQ answers must first be reviewed in the backend.
- If the answer is incorrect, backend users can correct the LLM answer and let the system re-learn / update memory.

Updated audit position:

This is important and should be made explicit in code and docs:

```text
ChatHistory / History table:
  allowed use: learning material, clustering, candidate QA generation, internal review
  forbidden use: direct customer-facing answer retrieval
```

Correct target flow:

```text
Customer asks FAQ
  -> Search ApprovedKnowledge / ApprovedFAQ only
  -> If confident approved answer exists:
       answer customer
  -> Else:
       generate draft answer or candidate QA
       send to Admin review queue
       do not treat chat history as authoritative answer
```

Backend review flow:

```text
LLM draft answer
  -> Admin reviewer approves / edits / rejects
  -> Approved answer becomes official FAQ / Knowledge
  -> Future customer answers use approved knowledge only
```

Required code change:

- `features/faq/handler.py` should not use History search results to answer customers directly.
- History search may be used only to support:
  - candidate draft generation
  - admin review suggestions
  - learning worker input
  - internal客服參考

Reclassified:

```text
Direct History-to-customer answer: P0 business logic violation
Approved FAQ-only customer answer: correct
```

### 2.4 Settlement response should only push after Teams message is actually sent

Owner clarification:

- For settlement-money questions, the system may LINE push「已轉達結算人員」only after it has actually sent the Teams message to the settlement group.

Updated required behavior:

```text
Settlement question
  -> record request
  -> send Teams message to settlement group
  -> if Teams send succeeds:
       write relay status = sent
       LINE push: 已轉達結算人員
  -> if Teams send fails / URL missing / timeout:
       write relay status = failed
       do not claim it was delivered to settlement staff
       alert internal operator or show in Admin dashboard
```

This remains a P0 correctness issue because the customer message must reflect actual relay status.

### 2.5 If CB code is not found, use fuzzy search and ask customer to confirm

Owner clarification:

- If order message is detected but CB code cannot be found, the bot should first try fuzzy search.
- If a likely CB code/name is found, ask customer to confirm whether it is the intended code.
- CB name should follow the same fuzzy-confirmation logic.

Updated target behavior:

```text
Customer: 買 XX可轉債 8張 122.65
  -> LLM extracts partial code/name
  -> exact lookup in CB_Info fails
  -> fuzzy search by code/name/alias
  -> if one strong candidate:
       ask: 請問您指的是「xxxxx 公司名轉債」嗎？請回覆是/否或提供正確代號。
  -> if multiple candidates:
       show top candidates and ask customer to choose
  -> if no good candidate:
       ask customer to provide the exact CB code/name
  -> no CSV until customer confirms a valid CB_Info record
```

Important rule:

```text
Fuzzy search may help ask follow-up questions.
Fuzzy search must not silently choose a security and generate CSV without confirmation.
```

Required task-state behavior:

- Store candidate list and pending confirmation in `Task.StateJson`.
- Next customer reply「是」or selected number should resolve to the confirmed CB code.
- Only then continue order slot filling / CSV generation.

### 2.6 CB_Info should sync from CMoney convertible-bond basic data

Owner clarification:

- CB_Info synchronization should come from CMoney.
- There is a CMoney data source/table representing convertible-bond basic data.

Updated architecture note:

`CB_Info` should be treated as a derived local lookup/cache table sourced from CMoney convertible-bond basic information.

Expected flow:

```text
CMoney convertible-bond basic data
  -> sync job / import script
  -> CB_Info in CBAS_LineBot
  -> order validation / fuzzy search / display name resolution
```

Recommended fields in `CB_Info` / sync metadata:

- security_code
- security_name
- underlying_stock_code, if available
- underlying_stock_name, if available
- market/status/listed flag, if available
- last_sync_at
- source = CMoney
- source_date or data_version

Required behavior:

- Order validation should use the synced `CB_Info` table.
- Fuzzy search should query the latest synced `CB_Info`.
- Admin or env check should show `CB_Info` row count and last sync time.
- If `CB_Info` is stale or empty, order CSV generation should be blocked.

---

## 3. Updated Review Findings

### 3.1 Landed / directionally correct

These parts are aligned with the target architecture:

1. `agent/orchestrator.py` centralizes message handling.
2. `intents/classifier.py` performs LLM intent classification and slot extraction.
3. `intents/router.py` uses deterministic dispatch to feature handlers.
4. `features/order/handler.py` generates CSV rather than calling a broker/trading API directly.
5. `features/settlement/handler.py` routes settlement questions toward human relay.
6. `storage/repos/message_log.py` and `storage/repos/llm_run.py` provide audit foundations.
7. Migration creates the core state/audit/knowledge tables.
8. `scripts/env_check.py` verifies DB, OpenAI, repos, CSV directory, and intent wiring.

### 3.2 Partial / needs correction

1. Multi-turn order state is not complete.
   - Missing fields are asked, but extracted fields are not fully persisted in `Task.StateJson`.
   - Next message may not reliably inherit previous order context.

2. FAQ learning and approval flow is incomplete.
   - There is FAQ / History search infrastructure.
   - But customer-facing answers must use approved knowledge only.
   - Chat history must not be used as direct retrieval for customer answers.

3. Settlement relay needs strict send-confirmation behavior.
   - Customer should only be told「已轉達結算人員」after Teams send succeeds.

4. CB_Info sync contract should be formalized.
   - It should clearly state CMoney as the source.
   - Need last sync timestamp / source metadata.
   - Order generation should block if CB_Info is stale or invalid.

---

## 4. Updated Priority List

### P0 — Must fix before real customer-facing usage

#### P0.1 Order webhook / message idempotency

LINE retry or duplicate message handling must not generate duplicate CSV files.

Required:

- Store LINE event/message ID.
- Add unique constraint or processed-event table.
- Duplicate event should return OK without re-running handlers.
- OrderLog should be tied to source message/request ID.

#### P0.2 CSV filename / serial uniqueness

Current second-based filename logic risks collision if two orders occur in the same second for the same customer.

Required:

- Use DB sequence / identity / UUID / message-id suffix / millisecond timestamp.
- Write file atomically.
- Never overwrite existing CSV.
- Add OrderLog uniqueness constraint.

#### P0.3 Valid CB code required before CSV

CSV must not be generated unless a valid `CB_Info` record is confirmed.

Required:

- Exact lookup first.
- If not found, fuzzy search by code/name.
- Ask customer to confirm candidate.
- Persist candidate confirmation state.
- Generate CSV only after confirmed valid CB code.

#### P0.4 FAQ answers must come from approved knowledge only

Customer-facing FAQ answer flow must not directly search chat history.

Required:

- Approved FAQ / Knowledge can answer customer.
- Chat history can generate candidate drafts only.
- Drafts must enter Admin review.
- Admin can approve/edit/reject.
- Edited approved answer becomes future official knowledge.

#### P0.5 Settlement push only after Teams success

Required:

- Teams URL missing / send failure / timeout must not mark relay as sent.
- Customer push「已轉達結算人員」only after actual send success.
- Failed relay must be logged and visible to Admin / internal operator.

#### P0.6 Multi-turn Task.StateJson for order slot filling

Required:

- Store extracted fields:
  - side
  - security_code
  - security_name
  - quantity
  - price
  - missing_fields
  - fuzzy_candidates
  - pending_confirmation
  - last_bot_question
- Next customer message must merge into previous state.
- Only complete validated state can generate CSV.

### P1 — Strongly recommended next

#### P1.1 CMoney -> CB_Info sync formalization

Required:

- Document CMoney convertible-bond basic data as source.
- Add sync timestamp / data version.
- Add env_check row count and last_sync_at display.
- Block orders if CB_Info stale / empty.

#### P1.2 Order success reply suppression

Required:

- After CSV generation, this bot should not send order success reply to customer.
- Existing委託/成交回報系統 remains responsible for customer push.
- Bot may still ask clarification questions before CSV generation.

#### P1.3 Tests for all financial guardrails

Add tests for:

- duplicate LINE event does not produce duplicate CSV
- same-second two orders do not overwrite CSV
- invalid CB code does not produce CSV
- fuzzy CB match asks confirmation, does not auto-generate CSV
- confirmed fuzzy candidate can proceed
- chat history is not used as direct customer answer
- FAQ draft requires Admin approval
- Teams failure does not push「已轉達」
- complete order generates CSV but no success LINE reply
- multi-turn order slot filling persists state

### P2 — Internal ops / future hardening

#### P2.1 Admin internal access controls

Because Admin is intranet-only, this is not a P0 blocker.

Recommended later:

- Keep Admin on internal IP only.
- Do not expose Admin via public tunnel.
- Add simple shared token / password if more users are added.
- Keep audit logs for Admin edits to FAQ / Knowledge / LineID / quota.

#### P2.2 Knowledge learning pipeline

After P0/P1 are stable:

```text
Chat history / unresolved questions
  -> miner
  -> cluster similar issues
  -> generate draft QA
  -> Admin review/edit/approve
  -> ApprovedKnowledge
  -> future customer FAQ answer
```

---

## 5. Recommended Instructions for Claude Code

Use the following as the next implementation request:

```text
請先暫停 learning 新功能擴充，改做 CBAS LINE Bot P0 correctness fixes。

Owner clarifications:
1. Admin backend only runs on enterprise intranet; public network security is not the current priority.
2. After order CSV generation, do not send order-success LINE reply. Existing middle-office委託/成交回報系統 will push customer status.
3. Chat history is training material only. Customer-facing FAQ answers must come only from approved FAQ/Knowledge. LLM draft answers must go through Admin approval/edit before becoming official knowledge.
4. Settlement questions may push「已轉達結算人員」only after Teams message is actually sent successfully.
5. If order intent cannot find exact CB code/name, perform fuzzy search and ask customer to confirm candidate. Do not generate CSV until a valid CB_Info record is confirmed.
6. CB_Info sync source is CMoney convertible-bond basic data. Add documentation/metadata for this sync source.

Implement in order:

A. Add LINE message/event idempotency so duplicate webhook retries cannot generate duplicate CSV.
B. Make order CSV filename/serial unique and atomic; never overwrite existing files.
C. Enforce order validation: valid confirmed CB_Info record, side, quantity, price required before CSV.
D. Add fuzzy CB code/name search with customer confirmation state in Task.StateJson.
E. Suppress order-success LINE reply after CSV generation.
F. Ensure Teams relay failure does not push「已轉達結算人員」.
G. Change FAQ handler so chat history is never used directly for customer answers; only approved FAQ/Knowledge can answer.
H. Formalize CMoney -> CB_Info sync docs/metadata and add env_check last_sync_at if available.
I. Add tests for all above cases.
```

---

## 6. Revised Go / No-Go Status

```text
Architecture direction: GO
Current prototype execution: GO
Production-like customer usage: NO-GO until P0 fixed
Admin intranet usage: acceptable for internal testing, assuming LAN-only exposure
Order CSV path: conceptually GO, but needs idempotency / uniqueness / validation fixes
FAQ learning: PARTIAL, must enforce approved-knowledge-only customer answering
Settlement relay: PARTIAL, must push only after Teams success
CB_Info source: clarified as CMoney; sync contract should be documented and checked
```

---

## 7. Final Audit Position

Claude Code is not fundamentally off-track. The refactor is going in the right architectural direction.

The next work should not be more features. The next work should be correctness hardening:

1. No duplicate orders.
2. No overwritten CSV.
3. No CSV without confirmed valid CB_Info.
4. No order-success customer text from this bot.
5. No chat-history direct answers to customers.
6. Settlement LINE push only after Teams delivery succeeds.
7. Multi-turn order state must be persisted and reused.
8. CMoney-to-CB_Info sync must be documented and validated.

Once these are fixed and tested, the project can safely continue toward the self-learning QA workflow.
