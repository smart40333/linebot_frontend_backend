# CBAS LINE Bot

Customer-service bot for the CBAS convertible-bond desk.
Architecture is **classifier → deterministic dispatch**: one cheap LLM call
per inbound message decides the intent + extracts structured fields, then a
pure-Python handler runs the side effects (DB writes, CSV, LINE push, Teams
relay). The LLM never makes binding/order/settlement decisions on its own.

For full status see [docs/STATUS.md](docs/STATUS.md);
feature-by-feature progress in [docs/FEATURES.md](docs/FEATURES.md).

## Architecture

```
LINE webhook
    │
    ▼
api/bot_app.py   (validate signature, ack 200)
    │
    ▼
agent/orchestrator.py
    │  resolve_customer (DB)
    │  log user message
    │  active task → state for classifier
    ▼
intents/classifier.py        ← single LLM call (gpt-4o-mini, JSON-only)
    │  → IntentResult{intent, confidence, name, email,
    │                 security_code, bs, qty, price, summary}
    ▼
intents/router.py            ← Python dict dispatch
    │
    ▼
features/<intent>/handler.py ← deterministic; may make focused LLM
    │                          sub-calls (e.g. FAQ answer phrasing)
    │
    ├─ DB writes (own repo only)
    ├─ optional file write (CSV)
    ├─ optional Teams relay
    └─ push LINE + log MessageLog + close Task
```

## Intents

| Intent | Trigger | Handler does |
|---|---|---|
| `identity`    | name + email | DB lookup → bind or queue Pending; system pushes the standard greeting |
| `order`       | 買/賣 + code/qty/price | write CSV (cp950) + OrderLog; missing fields → ask |
| `quota`       | 「還有額度嗎」「能買幾張」 | INSERT `Quota_Asking` + push receipt |
| `settlement`  | 交割款 / 扣款 / T+2 / 違約交割 | INSERT `SettlementRelay` + Power Automate → Teams + push receipt |
| `cbas_qa`     | CBAS 商品 / 履約 / 賣回 / 強贖 | `search_faq` → top match; high-score answer; low-score handoff |
| `system_help` | APP / 中台 / 操作 / 登入 | same handler as `cbas_qa` |
| `unclear`     | anything else | ask the customer to rephrase |

## Databases

`MSSQL @ 10.72.228.139`:

| DB | Role | Notable tables |
|---|---|---|
| `CBAS_LineBot` | Read + write (primary) | `LineID` · `Pending_Identify` · `Task` · `MessageLog` · `LLMRun` · `ToolCallLog` · `OrderLog` · `QuotaInquiryLog` · `Quota_Asking` · `SettlementRelay` · `HandoffLog` · `FAQ` · `History` · `KnowledgeDraft` · `Knowledge` · `CB_Info` |
| `CBAS`         | Read-only (legacy) | original LineID source for first-time copy |

`AS/400 @ DSN=PSCDB` (DB2 for i, library `FSPFLIB`):
- `FSPCS0M` (CBAS customer master) — pulled daily 17:00 into `CBAS_LineBot.dbo.LineID`

Apply migrations:
```bash
python scripts/run_migration.py db/migrations/001_init_cbas_linebot.sql
python scripts/run_migration.py db/migrations/002_copy_cbas_tables.sql
python scripts/run_migration.py db/migrations/003_pending_identify.sql
```

## Order CSV format (immutable contract with middle-office)

```
身分證,證券代號,BS,張數,價格,流水號
E123567638,36913,B,8,122.65,2026050511553
END
```

- Encoding: `cp950`
- Filename: `{CUSID}_{tail5}.csv` (tail5 = seconds-since-midnight zfill 5)
- Output dir: `./csv` (override via `CSV_OUTPUT_PATH`)

## Repo layout

```
src/cbas_linebot/
    core/                 config, logging
    domain/               enums + Pydantic schemas
    storage/
        db_linebot.py     pyodbc connect for CBAS_LineBot
        db_cbas.py        pyodbc connect for legacy CBAS
        db_as400.py       pyodbc connect for AS/400 (DSN=PSCDB)
        repos/            cross-cutting tables (Task, MessageLog, etc.)
    integrations/         openai_client, line_client, teams_client, admin_client
    intents/              classifier.py (LLM) + router.py (dispatch)
    agent/                orchestrator.py
    features/             one folder per business capability
        identity/         intake + sync + scheduler + notifications + admin + repo
        order/            handler + admin + repo
        quota/            handler + admin + repo
        settlement/       handler + admin + callback + repo
        faq/              handler + search + admin + repo
        unclear/          handler
        order_rejection/  callback (TODO)
        trade_lookup/     (skip — external script)
        learning/         ingest_faq + ingest_history (+ miner / qa_generator stubs)
    api/                  FastAPI apps + dashboard.html + websocket
    cli/                  run_bot, run_admin
```

## Run

```powershell
# editable install once
D:\miniconda3\envs\cbasenv\python.exe -m pip install -e .

# everything in one shot — admin :8002 + bot :8000 + Cloudflare Quick Tunnel
.\scripts\start_all.ps1

# the tunnel window prints the public URL; paste it into LINE Developer Console:
#     https://<random>.trycloudflare.com/webhook/line-bot
```

Stop with `.\scripts\stop_all.ps1` (or close the three windows).

Health check:
```powershell
$env:PYTHONPATH = "src"
D:\miniconda3\envs\cbasenv\python.exe scripts\env_check.py
```

## Safety guarantees by construction

- **No LLM-driven binding decisions** — verifying identity, registering quota,
  generating CSV, and relaying to settlement are all pure Python.
  The LLM only classifies and extracts text.
- **No fabricated settlement amounts** — there is no AS/400 settlement query
  function exposed to the bot. Settlement intent is always relayed to Teams.
- **Audit trail** — every classification → `LLMRun`, every push → `MessageLog`,
  every business write has its own log table (`OrderLog` / `QuotaInquiryLog` /
  `SettlementRelay` / `HandoffLog`). A customer complaint can be reconstructed
  end-to-end from the dashboard.

## Documentation

- [docs/STATUS.md](docs/STATUS.md) — current progress, what's done, what's next
- [docs/FEATURES.md](docs/FEATURES.md) — feature-by-feature checklist
- [docs/architecture/01_六泳道流程圖_v2.svg](docs/architecture/01_六泳道流程圖_v2.svg) — original swim-lane spec
