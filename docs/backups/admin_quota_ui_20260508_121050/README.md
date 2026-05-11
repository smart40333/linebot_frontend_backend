# Admin quota UI rollback backup

Created: 20260508_121050

This backup captures the current working Admin quota UI before additional visual tweaks requested after the purple/color-block version.

Rollback files:
- dashboard.html -> src/cbas_linebot/api/templates/dashboard.html
- inventory.py -> src/cbas_linebot/features/quota/inventory.py
- admin.py -> src/cbas_linebot/features/quota/admin.py
- repo.py -> src/cbas_linebot/features/quota/repo.py

After rollback, restart Admin with scripts/restart_admin_only.ps1.
