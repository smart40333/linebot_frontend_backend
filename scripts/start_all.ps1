# One-shot: launches admin (8002) + bot (8000) + cloudflared tunnel,
# each in its own console window so you can watch their logs independently.
#
# Usage:  pwsh scripts\start_all.ps1
# Stop:   pwsh scripts\stop_all.ps1   (kills all three)

$ErrorActionPreference = "Stop"
$root   = Split-Path -Parent $PSScriptRoot
$python = "D:\miniconda3\envs\cbasenv\python.exe"
$src    = Join-Path $root "src"

if (-not (Test-Path $python)) { throw "Python not found: $python" }

Write-Host "[start_all] project = $root"
Write-Host "[start_all] python  = $python"
Write-Host ""

function Start-Window {
    param([string]$Title, [string]$Cmd)
    Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-Command",
            "`$Host.UI.RawUI.WindowTitle = '$Title'; cd '$root'; `$env:PYTHONPATH='src'; $Cmd")
}

# 1. Admin (port 8002)  — also drives the 17:00 AS400 sync scheduler
Start-Window "CBAS admin :8002" `
    "& '$python' -m cbas_linebot.cli.run_admin"

# 2. Bot (port 8000)    — LINE webhook
Start-Window "CBAS bot :8000" `
    "& '$python' -m cbas_linebot.cli.run_bot"

# 3. Cloudflared tunnel → exposes localhost:8000 as https://bot.psccbas.com
Start-Window "CBAS tunnel" `
    "& '$python' '$root\scripts\start_tunnel.py' --port 8000 --hostname bot.psccbas.com"

Write-Host "All three started in separate windows."
Write-Host ""
Write-Host "LINE Developer Console webhook URL:"
Write-Host "  https://bot.psccbas.com/webhook/line-bot"
Write-Host ""
Write-Host "Admin dashboard: http://127.0.0.1:8002"
