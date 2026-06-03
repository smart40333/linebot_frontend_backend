@echo off
setlocal
chcp 65001 >nul

REM ============================================================
REM CBAS one-click launcher
REM Starts the full operator runtime:
REM   1) LineBot webhook + integrated monitor scheduler : 0.0.0.0:8000
REM   2) Direct Admin Dashboard                         : 0.0.0.0:8002
REM   3) Cloudflare Tunnel for LINE webhook             : bot.psccbas.com -> :8000
REM
REM 133008 / 105070 monitors are run by the integrated
REM LineBot scheduler inside cbas_linebot.cli.run_bot:
REM   src\cbas_linebot\features\monitors\scheduler.py
REM
REM Admin is the canonical cbas_linebot.cli.run_admin path,
REM not prototype bridge.
REM ============================================================

set PYTHON_EXE=D:\miniconda3\envs\cbasenv\python.exe
set LINEBOT_DIR=%~dp0
if "%LINEBOT_DIR:~-1%"=="\" set LINEBOT_DIR=%LINEBOT_DIR:~0,-1%
set PUBLIC_HEALTH=https://bot.psccbas.com/health
set PUBLIC_WEBHOOK=https://bot.psccbas.com/webhook/line-bot

echo [CBAS] Checking files...
if not exist "%PYTHON_EXE%" (
  echo [ERROR] Python not found: %PYTHON_EXE%
  pause
  exit /b 1
)
if not exist "%LINEBOT_DIR%\src\cbas_linebot\cli\run_bot.py" (
  echo [ERROR] LineBot run_bot.py not found:
  echo         %LINEBOT_DIR%\src\cbas_linebot\cli\run_bot.py
  pause
  exit /b 1
)
if not exist "%LINEBOT_DIR%\src\cbas_linebot\cli\run_admin.py" (
  echo [ERROR] Admin run_admin.py not found:
  echo         %LINEBOT_DIR%\src\cbas_linebot\cli\run_admin.py
  pause
  exit /b 1
)
if not exist "%LINEBOT_DIR%\scripts\start_tunnel.py" (
  echo [ERROR] Tunnel starter not found:
  echo         %LINEBOT_DIR%\scripts\start_tunnel.py
  pause
  exit /b 1
)

REM LineBot webhook + integrated 133008 / 105070 monitor scheduler.
REM Avoid duplicate by checking port 8000.
netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul
if errorlevel 1 (
  echo [START] LineBot webhook + integrated monitor scheduler on 0.0.0.0:8000
  start "CBAS LineBot :8000" cmd /K "cd /D "%LINEBOT_DIR%" && set PYTHONPATH=src && "%PYTHON_EXE%" -m cbas_linebot.cli.run_bot"
) else (
  echo [SKIP] LineBot port 8000 already listening.
)

REM Direct Admin Dashboard. Avoid duplicate by checking port 8002.
netstat -ano | findstr /R /C:":8002 .*LISTENING" >nul
if errorlevel 1 (
  echo [START] Direct Admin Dashboard on 0.0.0.0:8002
  start "CBAS Admin :8002" cmd /K "cd /D "%LINEBOT_DIR%" && set PYTHONPATH=src && "%PYTHON_EXE%" -m cbas_linebot.cli.run_admin"
) else (
  echo [SKIP] Admin port 8002 already listening.
)

REM Formal Cloudflare tunnel for the LINE Developers webhook URL.
REM If public health is already OK, do not start another tunnel window.
echo [CBAS] Checking Cloudflare tunnel: %PUBLIC_HEALTH%
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "try { $r = Invoke-WebRequest -Uri '%PUBLIC_HEALTH%' -UseBasicParsing -TimeoutSec 6; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }" >nul 2>nul
if errorlevel 1 (
  echo [START] Cloudflare Tunnel for LINE webhook: %PUBLIC_WEBHOOK%
  start "CBAS Tunnel bot.psccbas.com" cmd /K "cd /D "%LINEBOT_DIR%" && "%PYTHON_EXE%" scripts\start_tunnel.py --port 8000 --hostname bot.psccbas.com"
) else (
  echo [SKIP] Cloudflare tunnel already healthy: %PUBLIC_HEALTH%
)

echo.
echo [DONE] Startup commands issued.
echo.
echo URLs:
echo   LineBot local health     http://127.0.0.1:8000/health
echo   Direct Admin local       http://127.0.0.1:8002/
echo   Direct Admin LAN         http://10.72.228.120:8002/
echo   LINE public health       %PUBLIC_HEALTH%
echo   LINE public webhook      %PUBLIC_WEBHOOK%
echo.
echo Windows opened when not already running:
echo   CBAS LineBot :8000  ^(includes 133008 / 105070 scheduler^)
echo   CBAS Admin :8002
echo   CBAS Tunnel bot.psccbas.com
echo.
echo Monitor runtime:
echo   Integrated scheduler: %LINEBOT_DIR%\src\cbas_linebot\features\monitors\scheduler.py
echo   Health check:        http://127.0.0.1:8000/health
echo.
echo Admin is direct canonical runtime:
echo   %LINEBOT_DIR%\src\cbas_linebot\cli\run_admin.py
echo.
echo If LINE messages do not appear in Admin Board, first check:
echo   %PUBLIC_HEALTH%
echo.
pause
