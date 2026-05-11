# CB_Info ← CMoney Convertible-Bond Basic Data

(P1.1 of 2026-05-06 audit)

## Source of truth

`CBAS_LineBot.dbo.CB_Info` is the **only** lookup table the order handler
consults to validate the security a customer wants to trade. It is treated
as a derived / cached copy of CMoney's convertible-bond basic data —
**no order CSV is generated unless the security exists in this table**
(see `features/order/handler.py`).

## Required columns (already present)

| Column                 | Used for                                           |
|------------------------|----------------------------------------------------|
| `代號` / `CodeKey`     | Exact + fuzzy match against the customer's input  |
| `名稱`                 | Fuzzy match against name; display in confirmations |
| `UpdateDate` (datetime)| Freshness check (`scripts/env_check.py`)           |

`CodeKey` is a `PERSISTED COMPUTED` column (`CAST([代號] AS NVARCHAR(20))`)
added by `db/migrations/002_copy_cbas_tables.sql`. It exists so the LIKE
search in `repo._fuzzy_search_cb()` can use the index.

## How `CB_Info` is currently populated

`CBAS_LineBot.dbo.CB_Info` is the runtime lookup source. It is refreshed from
`CBAS.dbo.CB_Info`, which is the upstream CMoney-derived source table maintained
outside this LineBot repo.

Current refresh paths:

1. Manual full refresh / resync:
   - `scripts/resync_cbas_tables_to_linebot.py`
   - Copies `CBAS.dbo.LineID`, `CBAS.dbo.Quota_Asking`, and `CBAS.dbo.CB_Info`
     into `CBAS_LineBot.dbo.*` after creating timestamped backup tables under
     `CBAS_LineBot.dbo`.
2. Daily app scheduler:
   - `features/identity/scheduler.py` now schedules `cb_info_sync_daily` at
     17:10 Asia/Taipei.
   - Job implementation: `features/cmoney_sync/repo.py::sync_cb_info_from_cbas()`.
   - It creates a timestamped `CB_Info` backup, truncates/reloads from
     `CBAS.dbo.CB_Info`, and broadcasts a dashboard event.

Operational verification on 2026-05-11:

| Table | CBAS rows | CBAS_LineBot rows | Status |
|-------|-----------|-------------------|--------|
| `LineID` | 2588 | 2588 | matched |
| `Quota_Asking` | 388 | 388 | matched |
| `CB_Info` | 380 | 380 | matched |

`CB_Info.MAX(UpdateDate)` matched on both sides:
`2026-05-08 17:00:07.320000`.

Admin `/health` exposes scheduler next-run times under `scheduler_next_runs`,
including both `as400_sync_daily` and `cb_info_sync_daily`.

## Freshness check

`scripts/env_check.py` reads `MAX(UpdateDate)` and:

| State                                 | Result          |
|---------------------------------------|-----------------|
| `count = 0`                           | `[FAIL]`        |
| `MAX(UpdateDate)` older than 7 days   | `[WARN]`        |
| Otherwise                             | `[OK]`          |

## Order-side guarantees (already in code)

- `features/order/handler.py` calls `repo.find_by_code()` (exact) before
  generating CSV. If exact fails, it calls `repo.fuzzy_search_cb()` to
  surface candidates and **always** asks the customer to confirm —
  regardless of how confident the fuzzy match looked.
- The bot will never auto-pick a fuzzy candidate and write a CSV.
