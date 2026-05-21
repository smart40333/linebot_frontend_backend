# CBAS LineBot read-only monitoring dashboard launcher.
# This script only opens the terminal dashboard. It does not restart services,
# kill processes, write databases, push LINE, POST Teams, or generate CSV files.

$ErrorActionPreference = "Stop"
Set-Location "D:\Claude_Code\Hermes\LineBot"
$env:PYTHONPATH = "src"
& "D:\miniconda3\envs\cbasenv\python.exe" "tools\monitoring\linebot_terminal_dashboard.py" --interval 60

Write-Host ""
Write-Host "Dashboard closed."
Read-Host "Press Enter to exit"
