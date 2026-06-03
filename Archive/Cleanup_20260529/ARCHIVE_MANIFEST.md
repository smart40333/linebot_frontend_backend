# Cleanup archive manifest - 2026-05-29

Scope: high-confidence generated caches, root temp probes, obsolete one-off validation/report artifacts, old log files, and Hermes context import staging.

Not archived in this pass: ON_THE_WAY_105070, ON_THE_WAY_133008, start_cbas_linebot_and_admin.bat, .venv, learning_material/chats, active docs/FAQ/source/db/scripts/tools. These need owner/runtime confirmation or are active project assets.

- `.tmp_health_check.ps1` -> `Archive/Cleanup_20260529/.tmp_health_check.ps1`
- `.tmp_parse_start_all.ps1` -> `Archive/Cleanup_20260529/.tmp_parse_start_all.ps1`
- `.tmp_port_check.ps1` -> `Archive/Cleanup_20260529/.tmp_port_check.ps1`
- `.tmp_proc_check.ps1` -> `Archive/Cleanup_20260529/.tmp_proc_check.ps1`
- `.tmp_pytest` -> `Archive/Cleanup_20260529/.tmp_pytest`
- `.tmp_pytest_base` -> `Archive/Cleanup_20260529/.tmp_pytest_base`
- `.tmp_readonly_133008_payload_probe.py` -> `Archive/Cleanup_20260529/.tmp_readonly_133008_payload_probe.py`
- `.tmp_readonly_133008_probe.py` -> `Archive/Cleanup_20260529/.tmp_readonly_133008_probe.py`
- `.tmp_readonly_monitor_notification_probe.py` -> `Archive/Cleanup_20260529/.tmp_readonly_monitor_notification_probe.py`
- `.tmp_readonly_teams_config_shape.py` -> `Archive/Cleanup_20260529/.tmp_readonly_teams_config_shape.py`
- `.tmp_verify_start_all.ps1` -> `Archive/Cleanup_20260529/.tmp_verify_start_all.ps1`
- `.pytest_cache` -> `Archive/Cleanup_20260529/.pytest_cache`
- `src/cbas_linebot/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/__pycache__`
- `src/cbas_linebot/agent/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/agent/__pycache__`
- `src/cbas_linebot/api/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/api/__pycache__`
- `src/cbas_linebot/cli/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/cli/__pycache__`
- `src/cbas_linebot/core/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/core/__pycache__`
- `src/cbas_linebot/domain/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/domain/__pycache__`
- `src/cbas_linebot/features/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/__pycache__`
- `src/cbas_linebot/features/cmoney_sync/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/cmoney_sync/__pycache__`
- `src/cbas_linebot/features/faq/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/faq/__pycache__`
- `src/cbas_linebot/features/identity/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/identity/__pycache__`
- `src/cbas_linebot/features/learning/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/learning/__pycache__`
- `src/cbas_linebot/features/monitors/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/monitors/__pycache__`
- `src/cbas_linebot/features/order/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/order/__pycache__`
- `src/cbas_linebot/features/quota/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/quota/__pycache__`
- `src/cbas_linebot/features/settlement/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/settlement/__pycache__`
- `src/cbas_linebot/features/unclear/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/features/unclear/__pycache__`
- `src/cbas_linebot/integrations/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/integrations/__pycache__`
- `src/cbas_linebot/intents/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/intents/__pycache__`
- `src/cbas_linebot/storage/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/storage/__pycache__`
- `src/cbas_linebot/storage/repos/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/storage/repos/__pycache__`
- `scripts/__pycache__` -> `Archive/Cleanup_20260529/scripts/__pycache__`
- `tools/db/__pycache__` -> `Archive/Cleanup_20260529/tools/db/__pycache__`
- `tools/monitoring/__pycache__` -> `Archive/Cleanup_20260529/tools/monitoring/__pycache__`
- `tools/validation/__pycache__` -> `Archive/Cleanup_20260529/tools/validation/__pycache__`
- `tools/validation/scripts/__pycache__` -> `Archive/Cleanup_20260529/tools/validation/scripts/__pycache__`
- `tools/validation/tmp_overview_check.py` -> `Archive/Cleanup_20260529/tools/validation/tmp_overview_check.py`
- `tools/db/faq_answering_smoke_report.md` -> `Archive/Cleanup_20260529/tools/db/faq_answering_smoke_report.md`
- `tools/db/faq_retrieval_smoke_report.md` -> `Archive/Cleanup_20260529/tools/db/faq_retrieval_smoke_report.md`
- `tools/_install_karpathy_to_hermes.sh` -> `Archive/Cleanup_20260529/tools/_install_karpathy_to_hermes.sh`
- `docs/reviews/history_qa_candidates_docx_answered_for_review.csv.bak_before_owner_edit_field` -> `Archive/Cleanup_20260529/docs/reviews/history_qa_candidates_docx_answered_for_review.csv.bak_before_owner_edit_field`
- `docs/reviews/history_qa_candidates_docx_answered_for_review.md.bak_before_owner_edit_field` -> `Archive/Cleanup_20260529/docs/reviews/history_qa_candidates_docx_answered_for_review.md.bak_before_owner_edit_field`
- `docs/reviews/cbas_docx_knowledge_extract.txt` -> `Archive/Cleanup_20260529/docs/reviews/cbas_docx_knowledge_extract.txt`
- `hermes_context_import` -> `Archive/Cleanup_20260529/hermes_context_import`
- `logs/admin.log` -> `Archive/Cleanup_20260529/logs/admin.log`
- `logs/admin_stderr.log` -> `Archive/Cleanup_20260529/logs/admin_stderr.log`
- `logs/admin_stdout.log` -> `Archive/Cleanup_20260529/logs/admin_stdout.log`
- `logs/bot.log` -> `Archive/Cleanup_20260529/logs/bot.log`

## Additional cache cleanup after verification

- `src/cbas_linebot/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/__pycache__.archived_121504`
- `src/cbas_linebot/core/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/core/__pycache__.archived_121504`
- `src/cbas_linebot/storage/__pycache__` -> `Archive/Cleanup_20260529/src/cbas_linebot/storage/__pycache__.archived_121504`
