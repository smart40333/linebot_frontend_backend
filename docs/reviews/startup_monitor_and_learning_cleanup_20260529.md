# Startup / Monitor / Learning Cleanup Review - 2026-05-29

Scope: `/mnt/d/Claude_Code/Hermes/LineBot`

## 1. Final startup decision

Wayne's one-click entrypoint is kept as:

```bat
D:\Claude_Code\Hermes\LineBot\start_cbas_linebot_and_admin.bat
```

The BAT was updated so it starts only:

1. LineBot webhook + integrated monitor scheduler
   - port: `8000`
   - command: `D:\miniconda3\envs\cbasenv\python.exe -m cbas_linebot.cli.run_bot`
   - `PYTHONPATH=src`

2. Direct Admin Dashboard
   - port: `8002`
   - command: `D:\miniconda3\envs\cbasenv\python.exe -m cbas_linebot.cli.run_admin`
   - `PYTHONPATH=src`
   - canonical direct Admin runtime, not prototype bridge

The BAT no longer checks or launches repo-local `ON_THE_WAY_133008` / `ON_THE_WAY_105070` folders.

## 2. Current 133008 / 105070 monitor runtime

Reviewed files:

- `src/cbas_linebot/api/bot_app.py`
- `src/cbas_linebot/features/monitors/scheduler.py`
- `src/cbas_linebot/features/monitors/repo.py`
- `src/cbas_linebot/features/monitors/notifier.py`
- `src/cbas_linebot/core/config.py`

Flow:

```text
python -m cbas_linebot.cli.run_bot
  -> src/cbas_linebot/api/bot_app.py lifespan
  -> monitor_scheduler.start()
  -> scheduler loop 08:35-13:30, every 300 seconds
  -> repo.check_monitor('133008', notify=True, dry_run=False)
  -> repo.check_monitor('105070', notify=True, dry_run=False)
```

Teams send path:

```text
repo.check_monitor(...)
  -> notifier.send_power_automate(...)
  -> TEAMS_133008_URL / TEAMS_105070_URL / TEAMS_RELAY_URL from .env/settings
```

133008 email path:

```text
repo.check_monitor('133008', notify=True, dry_run=False)
  -> send_133008_email_files(...)
  -> writes transfer txt files to settings.monitor_133008_output_dir
  -> sends through local Outlook COM
  -> only if email succeeds does it proceed to Teams send
```

105070 integrated runtime sends Teams / Power Automate only; no email path was found for 105070.

Important distinction:

- `settings.monitor_133008_output_dir` defaults to `C:\Py_Project\ON_THE_WAY\output_files`.
- That is an output directory for generated 133008 transfer txt attachments, not a dependency on repo-local `ON_THE_WAY_133008/`.

## 3. Legacy ON_THE_WAY folders moved out of project

Because source code does not import/execute repo-local `ON_THE_WAY_*` folders after the BAT patch, these folders were moved outside the active project tree:

External archive:

```text
/mnt/d/Claude_Code/Hermes/LineBot_EXTERNAL_ARCHIVE/legacy_monitors_and_stale_docs_20260529/
```

Moved:

- `ON_THE_WAY_133008/`
- `ON_THE_WAY_105070/`

Manifest:

```text
/mnt/d/Claude_Code/Hermes/LineBot_EXTERNAL_ARCHIVE/legacy_monitors_and_stale_docs_20260529/MOVE_MANIFEST.md
```

## 4. Current observed running processes

Read-only Windows process check before the BAT patch showed current running process command lines include:

- `python.exe -m cbas_linebot.cli.run_bot`
- `python.exe -m cbas_linebot.cli.run_admin`

No running process matched:

- `C:\Py_Project\ON_THE_WAY\cbas_monitor.py`
- `C:\Py_Project\ON_THE_WAY_105070\cbas_monitor_105070.py`

Bot health check from Windows side:

- `http://127.0.0.1:8000/health` returned `status: ok`
- `monitor_scheduler.running: true`
- window: `08:35-13:30`
- interval: 300 seconds
- 133008 and 105070 both appeared in integrated scheduler status

## 5. Learning material cleanup

Wayne confirmed the only active/final LLM learning files are:

- `learning_material/FAQ/cbas_faq_learning_final.md`
- `learning_material/FAQ/cbas_faq_embedding_corpus.jsonl`

These two files were not moved.

Old chat/history/FAQ-answer staging artifacts were moved outside the project to:

```text
/mnt/d/Claude_Code/Hermes/LineBot_EXTERNAL_ARCHIVE/learning_legacy_20260529/
```

Manifest:

```text
/mnt/d/Claude_Code/Hermes/LineBot_EXTERNAL_ARCHIVE/learning_legacy_20260529/MOVE_MANIFEST.md
```

Moved items included:

- `learning_material/chats/`
- `docs/reviews/history_qa_candidates_*.csv`
- `docs/reviews/history_qa_candidates_*.md`
- `docs/reviews/faq_answering_live_test_20260527.md`
- old history-mining scripts:
  - `scripts/export_history_qa_candidates.py`
  - `scripts/rewrite_history_qa_with_docx.py`
- old FAQ learning archive:
  - `Archive/FAQ_Learning_20260525/`
- old archived backup/intermediate FAQ artifacts under `Archive/Cleanup_20260529/`

Verification after move:

- `learning_material/FAQ/cbas_faq_learning_final.md` exists.
- `learning_material/FAQ/cbas_faq_embedding_corpus.jsonl` exists.
- `learning_material/` now only contains `FAQ/`.
- No active project path matches remained for:
  - `history_qa`
  - `history_sq`
  - `rag_rebuild`
  - `cbas_knowledge_base`
  - `cbas_qa`
  - `FAQ常用`

## 6. Docs cleanup

Stale docs were moved outside the active project tree to the same external archive:

```text
/mnt/d/Claude_Code/Hermes/LineBot_EXTERNAL_ARCHIVE/legacy_monitors_and_stale_docs_20260529/
```

Kept active docs:

- `docs/handoff`
- `docs/WORK_LOG.md`
- `docs/cmoney_cb_info_sync.md`
- `docs/CBAS_LineBot_Formal_UAT_Preflight.md`
- `docs/runbooks/CBAS_LineBot_Startup_Runbook.md`
- `docs/plans/CBAS_LineBot_Phase1_Admin_Dashboard_Roadmap.md`
- `docs/monitoring/linebot_invariants.yaml`
- `docs/monitoring/POWER_AUTOMATE_TEAMS_FIX_20260515.md`
- `docs/reviews/startup_monitor_and_learning_cleanup_20260529.md`

Archived stale docs included old status/features snapshots, old UAT runbooks/reports, old daily LLM reviews, old monitoring handoffs/checklists, old memory-learning plan, and empty `docs/backups`, `docs/templates`, `docs/reviews/db_backups`.

## 7. Current rule

- One-click starts Bot/Admin.
- Bot startup starts integrated 133008 / 105070 scheduler.
- Repo-local `ON_THE_WAY_*` folders are no longer part of the active project tree.
- Final FAQ learning source is only the two files under `learning_material/FAQ/`.
