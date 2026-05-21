@echo off
setlocal

REM CBAS LineBot read-only monitoring dashboard launcher.
REM This script only opens the terminal dashboard. It does not restart services,
REM kill processes, write databases, push LINE, POST Teams, or generate CSV files.

cd /d D:\Claude_Code\Hermes\LineBot
if errorlevel 1 (
    echo [ERROR] Cannot cd to D:\Claude_Code\Hermes\LineBot
    pause
    exit /b 1
)

set PYTHONPATH=src
D:\miniconda3\envs\cbasenv\python.exe tools\monitoring\linebot_terminal_dashboard.py --interval 60

echo.
echo Dashboard closed.
pause
