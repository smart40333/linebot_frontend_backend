# CBAS LINE Bot Memory + Self-Learning QA Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task after Ethan reviews and approves.

**Goal:** Upgrade the existing CBAS LINE Bot from a stateless OpenAI intent parser into a stateful, auditable, progressively self-improving客服 QA / trading-assist workflow.

**Architecture:** Keep the current FastAPI + LINE + OpenAI + MSSQL architecture. Add a state layer first: message log, active issue tracking, context-aware intent parsing, and order slot filling. After that foundation is stable, add knowledge base, case mining, and AI-generated QA drafts with human review before production use.

**Tech Stack:** Python FastAPI, MSSQL via pyodbc, OpenAI Chat Completions / structured JSON, LINE Messaging API, existing Admin dashboard, optional later pgvector or MSSQL-based keyword/RAG search.

---

## 0. Current Codebase Review Summary

Project path:

```text
D:\Claude_Code\Hermes\LineBot
WSL: /mnt/d/Claude_Code/Hermes/LineBot
```

Current main files:

```text
bot/main.py              LINE webhook, bound/unbound routing, scheduler
bot/openai_api.py        OpenAI GPT-4o / GPT-4o-mini calls
bot/prompts.py           Current intent prompt with CB list
bot/intent_handler.py    order / credit_inquiry / other routing
bot/order_handler.py     CSV generation to UNC path using cp950
bot/credit_handler.py    Quota_Asking UPSERT + customer push
bot/identity_handler.py  name + email binding flow
bot/db.py                MSSQL access helpers
admin/main.py            Admin dashboard API and WebSocket backend
```

Syntax check performed:

```bash
cd /mnt/d/Claude_Code/Hermes/LineBot
python3 -m py_compile bot/*.py admin/*.py config.py
```

Result: passed.

Current flow:

```text
LINE message
  -> bot/main.py
  -> check LineID binding
  -> for bound users:
       get CB list
       build_intent_prompt(cb_list)
       openai_api.parse_intent(system_prompt, message_text)
       intent_handler.handle_intent(...)
         order          -> order_handler.handle_order -> write CSV only
         credit_inquiry -> credit_handler.handle_credit -> write Quota_Asking + push confirmation
         other          -> log only
  -> for unbound users:
       identity_handler.handle_identity
```

Current system strengths:

1. Identity binding is already implemented.
2. Order flow is safer than direct AI trading: AI generates CSV only; middle-office trading software and trader perform final confirmation.
3. Credit inquiry already becomes structured data in `dbo.Quota_Asking`.
4. Service boundaries are clear: Bot 8000, Admin 8002, Cloudflare tunnel.
5. Current push behavior is conservative: order does not push; unrecognized intent does not push; credit inquiry pushes only registration confirmation.

Main gaps relative to the target system:

1. No conversation memory.
2. No active issue / task state.
3. No durable message log for learning.
4. No LLM run audit log.
5. No case base.
6. No approved knowledge base / RAG.
7. No AI-generated knowledge drafts.
8. `other` and low-confidence cases are not captured as learning material.
9. Missing order fields are logged but not used to ask follow-up questions.
10. Current prompt is monolithic and stateless.

---

## 1. Design Principle

Do not replace the existing working bot.

Add capabilities in layers:

```text
Layer 1: Message / LLM / order audit logs
Layer 2: Issue state and order slot filling
Layer 3: Context-aware intent parsing
Layer 4: Admin visibility for issues and logs
Layer 5: Knowledge base and FAQ/RAG
Layer 6: Learning worker that proposes QA drafts
Layer 7: Human-reviewed knowledge promotion
```

Important safety rule:

```text
AI may discover new issues and propose new QA entries.
AI should not silently modify the production knowledge base for medium/high risk financial workflows.
```

Recommended approval policy:

```text
Low risk:    can be auto-drafted; optional auto-approve later.
Medium risk: human review required.
High risk:   human review + version control required.
```

Examples:

```text
Low risk:
- LINE Bot usage help
- UI operation guidance
- generic CSV formatting help

Medium risk:
- order parsing rules
- quota inquiry flow
- middle-office import troubleshooting

High risk:
- settlement/payment issues
- trading restrictions
- anything that may affect customer rights or order execution
```

---

## 2. Target Architecture

Near-term target:

```text
LINE
  -> bot/main.py
  -> memory.log_user_message
  -> issue_manager.get_active_issue
  -> context_builder.build_intent_context
  -> openai_api.parse_intent_with_context
  -> memory.log_llm_run
  -> issue_manager.apply_ai_result
  -> intent_handler.handle_intent
       order complete    -> write CSV + order log + close issue
       order incomplete  -> ask follow-up + update issue
       credit_inquiry    -> Quota_Asking + issue log
       settlement        -> handoff issue / manual handling
       faq               -> later knowledge answer
       other             -> unknown issue / learning material
  -> memory.log_assistant_action
  -> LINE push / Admin update if needed
```

Longer-term learning loop:

```text
MessageLog + Issue + OrderLog + manual outcomes
  -> learning/miner.py
  -> cluster unresolved / repeated / corrected cases
  -> learning/qa_generator.py
  -> LineBot_KnowledgeDraft
  -> Admin review
  -> LineBot_Knowledge
  -> future RAG answers
```

---

## 3. Proposed Database Tables

Use MSSQL first to minimize operational complexity.

### 3.1 dbo.LineBot_MessageLog

Purpose: Store all meaningful user, assistant, system, and action messages. This is the raw material for memory, audit, and learning.

Suggested DDL:

```sql
CREATE TABLE dbo.LineBot_MessageLog (
    ID BIGINT IDENTITY(1,1) PRIMARY KEY,
    LineID VARCHAR(100) NOT NULL,
    CUSID VARCHAR(20) NULL,
    CUSNAME NVARCHAR(50) NULL,
    Role VARCHAR(20) NOT NULL, -- user / assistant / system / action / human
    MessageText NVARCHAR(MAX) NULL,
    Intent VARCHAR(50) NULL,
    EntitiesJson NVARCHAR(MAX) NULL,
    Confidence VARCHAR(20) NULL,
    IssueID BIGINT NULL,
    LineMessageID VARCHAR(100) NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE()
);

CREATE INDEX IX_LineBot_MessageLog_LineID_CreatedAt
ON dbo.LineBot_MessageLog(LineID, CreatedAt DESC);

CREATE INDEX IX_LineBot_MessageLog_IssueID
ON dbo.LineBot_MessageLog(IssueID);
```

### 3.2 dbo.LineBot_Issue

Purpose: Track current multi-turn customer task/issue.

Suggested DDL:

```sql
CREATE TABLE dbo.LineBot_Issue (
    IssueID BIGINT IDENTITY(1,1) PRIMARY KEY,
    LineID VARCHAR(100) NOT NULL,
    CUSID VARCHAR(20) NULL,
    IssueType VARCHAR(50) NOT NULL, -- order / credit_inquiry / settlement / faq / unknown
    Status VARCHAR(30) NOT NULL,    -- active / waiting_user / completed / cancelled / handoff
    Summary NVARCHAR(MAX) NULL,
    StateJson NVARCHAR(MAX) NULL,
    MissingFieldsJson NVARCHAR(MAX) NULL,
    LastUserMessage NVARCHAR(MAX) NULL,
    LastBotMessage NVARCHAR(MAX) NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE(),
    UpdatedAt DATETIME NOT NULL DEFAULT GETDATE(),
    ClosedAt DATETIME NULL
);

CREATE INDEX IX_LineBot_Issue_LineID_Status_UpdatedAt
ON dbo.LineBot_Issue(LineID, Status, UpdatedAt DESC);
```

### 3.3 dbo.LineBot_LLMRun

Purpose: Audit every LLM call for debugging and prompt/model improvement.

Suggested DDL:

```sql
CREATE TABLE dbo.LineBot_LLMRun (
    RunID BIGINT IDENTITY(1,1) PRIMARY KEY,
    Purpose VARCHAR(50) NOT NULL, -- intent_parse / identity_check / response_generate / learning
    LineID VARCHAR(100) NULL,
    CUSID VARCHAR(20) NULL,
    PromptVersion VARCHAR(50) NULL,
    Model VARCHAR(50) NULL,
    InputJson NVARCHAR(MAX) NULL,
    OutputJson NVARCHAR(MAX) NULL,
    Error NVARCHAR(MAX) NULL,
    LatencyMs INT NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE()
);

CREATE INDEX IX_LineBot_LLMRun_Purpose_CreatedAt
ON dbo.LineBot_LLMRun(Purpose, CreatedAt DESC);
```

### 3.4 dbo.LineBot_OrderLog

Purpose: Track generated CSV files and order parsing outcomes.

Suggested DDL:

```sql
CREATE TABLE dbo.LineBot_OrderLog (
    OrderLogID BIGINT IDENTITY(1,1) PRIMARY KEY,
    IssueID BIGINT NULL,
    LineID VARCHAR(100) NULL,
    CUSID VARCHAR(20) NULL,
    CUSNAME NVARCHAR(50) NULL,
    SecurityCode VARCHAR(20) NULL,
    SecurityName NVARCHAR(100) NULL,
    BS VARCHAR(2) NULL,
    Quantity INT NULL,
    Price DECIMAL(18,4) NULL,
    CsvPath NVARCHAR(500) NULL,
    CsvSerial VARCHAR(50) NULL,
    Status VARCHAR(30) NOT NULL, -- generated / skipped_error / write_failed
    Error NVARCHAR(MAX) NULL,
    SourceMessage NVARCHAR(MAX) NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE()
);

CREATE INDEX IX_LineBot_OrderLog_CUSID_CreatedAt
ON dbo.LineBot_OrderLog(CUSID, CreatedAt DESC);
```

### 3.5 Later: dbo.LineBot_KnowledgeDraft

Purpose: Store AI-proposed QA / SOP improvements before human review.

```sql
CREATE TABLE dbo.LineBot_KnowledgeDraft (
    DraftID BIGINT IDENTITY(1,1) PRIMARY KEY,
    Title NVARCHAR(200) NOT NULL,
    Category VARCHAR(50) NULL,
    ProposedContent NVARCHAR(MAX) NOT NULL,
    SourceMessageIDs NVARCHAR(MAX) NULL,
    SourceIssueIDs NVARCHAR(MAX) NULL,
    RiskLevel VARCHAR(20) NOT NULL, -- low / medium / high
    Status VARCHAR(20) NOT NULL DEFAULT 'pending', -- pending / approved / rejected / merged
    Reviewer NVARCHAR(50) NULL,
    ReviewComment NVARCHAR(MAX) NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE(),
    ReviewedAt DATETIME NULL
);
```

### 3.6 Later: dbo.LineBot_Knowledge

Purpose: Approved production knowledge used for customer answers.

```sql
CREATE TABLE dbo.LineBot_Knowledge (
    KnowledgeID BIGINT IDENTITY(1,1) PRIMARY KEY,
    Title NVARCHAR(200) NOT NULL,
    Category VARCHAR(50) NULL,
    Content NVARCHAR(MAX) NOT NULL,
    Tags NVARCHAR(MAX) NULL,
    RiskLevel VARCHAR(20) NOT NULL,
    Status VARCHAR(20) NOT NULL DEFAULT 'active', -- active / deprecated
    Version INT NOT NULL DEFAULT 1,
    ApprovedBy NVARCHAR(50) NULL,
    ApprovedAt DATETIME NULL,
    CreatedAt DATETIME NOT NULL DEFAULT GETDATE(),
    UpdatedAt DATETIME NOT NULL DEFAULT GETDATE()
);
```

---

## 4. Sprint Roadmap

## Sprint 1: Stateful Order Flow and Audit Foundation

**Primary goal:** Make the bot remember the current customer issue and support multi-turn order slot filling.

Expected result:

```text
Customer: 買萬潤五
Bot: 您的委託資訊尚不完整，請補充張數與價格。
Customer: 3張 118
Bot/system: recognizes this completes the prior order issue and generates CSV.
```

Important: The bot still must not claim that an order is executed. It can say it is missing information or that the request has been sent to the existing middle-office confirmation process only if that is approved behavior.

### Task 1: Add database DDL file

**Objective:** Add a SQL migration file for the new state/audit tables.

**Files:**
- Create: `db/migrations/001_linebot_memory_issue_audit.sql`

**Implementation:**

Add the DDL from section 3.1 to 3.4.

**Verification:**

Review SQL manually before executing on production MSSQL.

Expected tables after execution:

```text
dbo.LineBot_MessageLog
dbo.LineBot_Issue
dbo.LineBot_LLMRun
dbo.LineBot_OrderLog
```

### Task 2: Add config toggles

**Objective:** Add feature flags so the new stateful flow can be enabled gradually.

**Files:**
- Modify: `config.py`

**Add settings:**

```python
ENABLE_LINEBOT_MEMORY: bool = os.getenv("ENABLE_LINEBOT_MEMORY", "true").lower() == "true"
ENABLE_ORDER_FOLLOWUP_PUSH: bool = os.getenv("ENABLE_ORDER_FOLLOWUP_PUSH", "true").lower() == "true"
RECENT_MESSAGE_LIMIT: int = int(os.getenv("RECENT_MESSAGE_LIMIT", "10"))
ACTIVE_ISSUE_TTL_HOURS: int = int(os.getenv("ACTIVE_ISSUE_TTL_HOURS", "24"))
```

**Verification:**

Run:

```bash
cd /mnt/d/Claude_Code/Hermes/LineBot
python3 -m py_compile config.py
```

Expected: no output, exit code 0.

### Task 3: Add memory.py

**Objective:** Centralize message and LLM audit logging.

**Files:**
- Create: `bot/memory.py`
- Modify: `bot/db.py`

**Required functions in `bot/memory.py`:**

```python
async def log_user_message(line_user_id, cusid, cusname, message_text, line_message_id=None, issue_id=None): ...
async def log_assistant_message(line_user_id, cusid, cusname, message_text, intent=None, entities=None, confidence=None, issue_id=None): ...
async def log_system_action(line_user_id, cusid, cusname, action_text, intent=None, entities=None, issue_id=None): ...
async def get_recent_messages(line_user_id, limit=10): ...
async def log_llm_run(purpose, line_user_id=None, cusid=None, prompt_version=None, model=None, input_data=None, output_data=None, error=None, latency_ms=None): ...
```

**Required functions in `bot/db.py`:**

```python
async def insert_message_log(...): ...
async def get_recent_message_logs(line_user_id: str, limit: int = 10) -> list[dict]: ...
async def insert_llm_run(...): ...
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/memory.py bot/db.py
```

Expected: no output, exit code 0.

### Task 4: Add issue_manager.py

**Objective:** Track active customer issues.

**Files:**
- Create: `bot/issue_manager.py`
- Modify: `bot/db.py`

**Required functions:**

```python
async def get_active_issue(line_user_id: str) -> dict | None: ...
async def create_issue(line_user_id, cusid, issue_type, status, summary="", state=None, missing_fields=None, last_user_message="", last_bot_message="") -> int: ...
async def update_issue(issue_id, status=None, summary=None, state=None, missing_fields=None, last_user_message=None, last_bot_message=None): ...
async def close_issue(issue_id, status="completed"): ...
async def apply_ai_result_to_issue(active_issue, ai_result, line_user_id, cusid, message_text): ...
```

First version should support only order issues well. Other issue types can be stored simply.

**Verification:**

Run:

```bash
python3 -m py_compile bot/issue_manager.py bot/db.py
```

Expected: no output, exit code 0.

### Task 5: Add context_builder.py

**Objective:** Build context for OpenAI using recent messages and active issue.

**Files:**
- Create: `bot/context_builder.py`

**Required function:**

```python
async def build_intent_context(line_user_id: str, customer: dict, message_text: str, cb_list: list[dict], active_issue: dict | None) -> dict:
    return {
        "customer": {...},
        "active_issue": {...},
        "recent_messages": [...],
        "current_message": message_text,
        "cb_list": [...],
    }
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/context_builder.py
```

Expected: no output, exit code 0.

### Task 6: Add context-aware prompt

**Objective:** Make intent parsing aware of active issue and recent conversation.

**Files:**
- Modify: `bot/prompts.py`

**Add:**

```python
PROMPT_VERSION_INTENT_CONTEXT_V1 = "intent_context_v1"

def build_contextual_intent_prompt(cb_list: list[dict], active_issue: dict | None = None, recent_messages: list[dict] | None = None) -> str:
    ...
```

**New output schema should include:**

```json
{
  "intent": "order|credit_inquiry|settlement|faq|other",
  "action": "create_issue|update_issue|complete_order|handoff|answer|ignore",
  "security_code": "",
  "security_name": "",
  "bs": "B|S|null",
  "quantity": null,
  "price": null,
  "confidence": "high|medium|low",
  "missing_fields": [],
  "needs_user_reply": false,
  "reply_text": "",
  "error": null
}
```

Important prompt rule:

```text
If active_issue exists and current message appears to provide missing fields, update the active issue instead of treating the message as unrelated.
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/prompts.py
```

Expected: no output, exit code 0.

### Task 7: Improve OpenAI wrapper

**Objective:** Add LLM run logging and prepare for structured JSON parsing.

**Files:**
- Modify: `bot/openai_api.py`

**Add function:**

```python
async def parse_intent_with_context(system_prompt: str, user_message: str, context: dict, line_user_id: str = "", cusid: str = "") -> dict:
    ...
```

Implementation guidance:

1. Use model `gpt-4o` initially.
2. Keep `temperature=0`.
3. Include context as a separate user/developer style message or embedded JSON after the system prompt.
4. Call `resp.raise_for_status()`.
5. Capture latency.
6. Log input/output/error using `memory.log_llm_run`.
7. Return a safe fallback:

```python
{"intent": "other", "action": "ignore", "confidence": "low", "error": "AI服務異常"}
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/openai_api.py
```

Expected: no output, exit code 0.

### Task 8: Modify handle_bound_user flow

**Objective:** Insert memory, issue, and context-aware parsing into the existing main flow.

**Files:**
- Modify: `bot/main.py`

Current flow should become:

```python
customer = await db.get_customer_by_uid(line_user_id)
cusid = customer.get("CUSID", "")
cusname = customer.get("CUSNAME", "")

await memory.log_user_message(...)

active_issue = await issue_manager.get_active_issue(line_user_id)
cb_list = await db.get_cb_list()
context = await context_builder.build_intent_context(...)
system_prompt = build_contextual_intent_prompt(cb_list, active_issue, context["recent_messages"])
ai_result = await openai_api.parse_intent_with_context(system_prompt, message_text, context, line_user_id, cusid)

issue = await issue_manager.apply_ai_result_to_issue(...)
await handle_intent(ai_result, cusid, cusname, line_user_id, display_name, issue=issue)
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/main.py
```

Expected: no output, exit code 0.

### Task 9: Modify intent_handler signature and routing

**Objective:** Allow handlers to receive issue context and return action results.

**Files:**
- Modify: `bot/intent_handler.py`
- Modify: `bot/order_handler.py`
- Modify: `bot/credit_handler.py` if needed

Change signature:

```python
async def handle_intent(ai_result, cusid, cusname, line_user_id, display_name, issue=None):
```

Return result shape:

```python
{
    "handled": True,
    "action": "csv_written|asked_followup|quota_registered|handoff|ignored",
    "reply_text": "",
    "issue_id": ...
}
```

**Verification:**

Run:

```bash
python3 -m py_compile bot/intent_handler.py bot/order_handler.py bot/credit_handler.py
```

Expected: no output, exit code 0.

### Task 10: Add order validation and follow-up behavior

**Objective:** When order info is incomplete, ask follow-up instead of silently logging.

**Files:**
- Modify: `bot/order_handler.py`
- Possibly modify: `bot/line_api.py`, `bot/issue_manager.py`, `bot/db.py`

Behavior:

1. If intent is order but required fields are missing:
   - update/create issue status `waiting_user`
   - save missing fields
   - push a safe clarification message

2. If fields are complete:
   - validate security_code, BS, quantity, price
   - write CSV
   - insert `LineBot_OrderLog`
   - close issue

Safe follow-up message example:

```text
您的委託資訊尚不完整，請補充張數與價格。
例如：3張 118
```

Do not say:

```text
已下單
已成交
委託已完成
```

CSV filename improvement:

Current filename uses `CUSID_HHMMX.csv`, which may collide within a 10-second window. Change to include seconds/milliseconds or message-derived suffix:

```text
{cusid}_{YYYYMMDDHHMMSSfff}.csv
```

**Verification:**

Manual test scenarios:

```text
Input 1: 買萬潤五
Expected: no CSV, issue waiting_user, bot asks for missing quantity/price.

Input 2: 3張 118
Expected: same issue updated, CSV generated if security and side were retained.
```

Compile:

```bash
python3 -m py_compile bot/order_handler.py
```

Expected: no output, exit code 0.

---

## Sprint 2: Admin Visibility and Safer Operations

**Primary goal:** Make the new memory/issue layer observable to Ethan/admin users.

### Task 11: Add admin issue APIs

**Files:**
- Modify: `admin/main.py`

Add endpoints:

```text
GET /api/issues?status=active
GET /api/issues/{issue_id}
POST /api/issues/{issue_id}/close
POST /api/issues/{issue_id}/handoff
GET /api/message-log?line_id=...&limit=50
GET /api/llm-runs?line_id=...&limit=50
GET /api/order-log?cusid=...&limit=50
```

**Verification:**

Use browser or curl internally.

### Task 12: Add minimal Admin UI tab

**Files:**
- Modify: `admin/templates/index.html`

Add tab:

```text
Issues / 對話狀態
```

Show:

```text
IssueID, CUSID, IssueType, Status, Summary, UpdatedAt, LastUserMessage, LastBotMessage
```

This can be simple HTML/JS first.

---

## Sprint 3: Knowledge Base and FAQ/RAG Foundation

**Primary goal:** Move manually maintained prompt knowledge into a database-backed approved knowledge base.

### Task 13: Add Knowledge tables

Use DDL from section 3.5 and 3.6.

### Task 14: Add knowledge.py

**Files:**
- Create: `bot/knowledge.py`
- Modify: `bot/db.py`

Functions:

```python
async def search_knowledge(query: str, category: str | None = None, limit: int = 5) -> list[dict]: ...
async def get_active_knowledge(limit: int = 100) -> list[dict]: ...
```

First version can use SQL LIKE / keyword search. RAG/vector can come later.

### Task 15: Add FAQ / settlement routing

Extend intent schema:

```text
settlement: always manual/handoff because backend settlement data is unavailable.
faq: answer only from approved knowledge.
```

Settlement safe reply:

```text
交割款相關問題需要由專人依您的帳戶資料確認，我已幫您轉交人工處理。為加速確認，請補充您想查詢的是扣款狀態、T+2交割金額，或其他交割問題。
```

---

## Sprint 4: Learning Worker and QA Drafts

**Primary goal:** Turn unresolved/handled customer interactions into reviewable knowledge drafts.

### Task 16: Add learning/miner.py

**Files:**
- Create: `learning/miner.py`

Find candidate cases:

```text
intent = other
confidence = low
issue status = handoff
order error / skipped_error
customer repeated follow-up
manual close with resolution
```

### Task 17: Add learning/qa_generator.py

**Files:**
- Create: `learning/qa_generator.py`

Generate draft:

```json
{
  "title": "...",
  "category": "order|faq|settlement|credit|system",
  "proposed_content": "...",
  "risk_level": "low|medium|high",
  "source_message_ids": [...],
  "source_issue_ids": [...],
  "why_this_matters": "..."
}
```

### Task 18: Add Admin review APIs

**Files:**
- Modify: `admin/main.py`

Endpoints:

```text
GET /api/knowledge-drafts?status=pending
POST /api/knowledge-drafts/{draft_id}/approve
POST /api/knowledge-drafts/{draft_id}/reject
POST /api/knowledge-drafts/{draft_id}/merge
```

Approval creates or updates `dbo.LineBot_Knowledge`.

---

## 5. Prompt Design Notes

Current `bot/prompts.py` should evolve from one monolithic prompt to multiple prompt builders.

Recommended prompt functions:

```python
def build_contextual_intent_prompt(...): ...
def build_order_slot_filling_prompt(...): ...
def build_knowledge_answer_prompt(...): ...
def build_learning_summary_prompt(...): ...
def build_guardrail_prompt(...): ...
```

For Sprint 1, only `build_contextual_intent_prompt` is needed.

Important rules for intent prompt:

```text
1. Only output JSON.
2. Never claim order execution or completion.
3. If order info is incomplete, return needs_user_reply=true and missing_fields.
4. If active_issue exists, treat short replies as potential updates to that issue.
5. Settlement/payment questions should not invent data; classify as settlement/handoff.
6. If uncertain, confidence=low and action=handoff or ignore depending on risk.
```

---

## 6. Suggested JSON Schema for Intent Parser

```json
{
  "intent": "order",
  "action": "update_issue",
  "security_code": "61993",
  "security_name": "XX可轉債",
  "bs": "B",
  "quantity": 3,
  "price": 118.5,
  "confidence": "high",
  "missing_fields": [],
  "needs_user_reply": false,
  "reply_text": "",
  "error": null,
  "reason": "客戶補齊上一筆委託的張數與價格"
}
```

Allowed values:

```text
intent:
- order
- credit_inquiry
- settlement
- faq
- other

action:
- create_issue
- update_issue
- complete_order
- handoff
- answer
- ignore

confidence:
- high
- medium
- low
```

---

## 7. Testing Scenarios

### 7.1 Order slot filling

Scenario A:

```text
User: 買萬潤五
Expected:
- intent=order
- missing_fields includes quantity and price
- no CSV
- issue status=waiting_user
- bot asks for quantity and price
```

Scenario B:

```text
User: 3張 118
Context: active order issue exists for 萬潤五 buy
Expected:
- intent=order
- action=complete_order
- quantity=3
- price=118
- CSV generated
- issue closed
```

Scenario C:

```text
User: 改成賣出
Context: active order issue exists
Expected:
- bs changes to S
- issue remains active/waiting if other fields missing
```

### 7.2 Credit inquiry

```text
User: 萬潤五還有額度嗎，可以買3張嗎
Expected:
- intent=credit_inquiry
- Quota_Asking upsert
- customer receives registration confirmation
- message logged
```

### 7.3 Settlement

```text
User: 我明天要繳多少交割款
Expected:
- intent=settlement
- no invented payment data
- handoff/manual handling issue created
```

### 7.4 Unknown / learning material

```text
User: 中台按鈕沒有跑出來
Expected:
- if no knowledge exists, issue_type=unknown or faq
- message logged
- later learning worker can propose QA draft
```

---

## 8. Operational Notes

1. Keep using MSSQL first.
2. Do not add vector DB until MessageLog/Issue/Knowledge basics are stable.
3. Keep the current OpenAI API integration but improve logging and context.
4. Do not expose Hermes Agent directly to customer LINE traffic.
5. Hermes can be used internally for:
   - review support
   - generating QA drafts
   - daily issue summaries
   - prompt improvement
   - code maintenance
6. Preserve current conservative financial behavior.
7. All customer-visible new behavior should be feature-flagged initially.

---

## 9. Immediate Next Action After Review

After Ethan approves this plan, begin Sprint 1 in this order:

```text
1. Create db/migrations/001_linebot_memory_issue_audit.sql
2. Add config feature flags
3. Implement bot/memory.py + db logging helpers
4. Implement bot/issue_manager.py + db issue helpers
5. Implement bot/context_builder.py
6. Add contextual prompt
7. Add parse_intent_with_context
8. Modify handle_bound_user flow
9. Modify intent_handler signature
10. Modify order_handler for incomplete-order follow-up and order log
```

Recommended first checkpoint:

```text
Stop after tasks 1-4 and verify tables + basic logging before changing production message behavior.
```

Recommended second checkpoint:

```text
Enable stateful order follow-up only for a small internal test LINE account before enabling for all customers.
```

---

## 10. Final Summary

The current bot is a good first-generation automation system. The next upgrade should not be a rewrite. It should add state and learning foundations around the existing flow.

The key first deliverable is:

```text
A customer can provide incomplete order information, then complete it in a later LINE message, and the bot correctly ties both messages to the same active issue.
```

Once that is stable, the same infrastructure enables:

```text
- better FAQ handling
- settlement handoff tracking
- case history
- auto-mined unresolved questions
- AI-generated QA drafts
- reviewed production knowledge
```

This is the path from a stateless OpenAI API bot to a controlled self-improving CBAS客服 QA system.
