$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = "D:\miniconda3\envs\cbasenv\python.exe"
$hostname = "bot.psccbas.com"

if (-not (Test-Path $python)) { throw "Python not found: $python" }
if (-not (Test-Path $root)) { throw "Project root not found: $root" }

Write-Host "[start_cloudflared_only] starting cloudflared tunnel for https://$hostname -> http://localhost:8000"
$cmd = "`$Host.UI.RawUI.WindowTitle='CBAS tunnel : $hostname'; cd '$root'; & '$python' '$root\scripts\start_tunnel.py' --port 8000 --hostname $hostname"
Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-Command", $cmd)
Write-Host "[start_cloudflared_only] LINE webhook URL: https://$hostname/webhook/line-bot"
