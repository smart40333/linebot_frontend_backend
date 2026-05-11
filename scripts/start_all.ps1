# One-shot single-window launcher: admin (8002) + bot (8000) + cloudflared tunnel.
#
# Usage:
#   cd D:\Claude_Code\Hermes\LineBot
#   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_all.ps1
#
# Stop:
#   Press Ctrl+C in this window, or run scripts\stop_all.ps1 from another shell.

$ErrorActionPreference = "Stop"
$root   = Split-Path -Parent $PSScriptRoot
$python = "D:\miniconda3\envs\cbasenv\python.exe"
$src    = Join-Path $root "src"

if (-not (Test-Path $python)) { throw "Python not found: $python" }

Write-Host "[start_all] project = $root"
Write-Host "[start_all] python  = $python"
Write-Host "[start_all] mode    = single window"
Write-Host ""

function Stop-Existing {
    Write-Host "[start_all] stopping old cloudflared/start_tunnel windows..."
    Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
    Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'start_tunnel.py|CBAS tunnel' } |
        ForEach-Object {
            try {
                Write-Host "  stopping PID $($_.ProcessId) $($_.Name)"
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            } catch {}
        }

    Write-Host "[start_all] freeing ports 8000 / 8002 if already in use..."
    foreach ($port in @(8000, 8002)) {
        $ownerProcessIds = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($ownerProcessId in $ownerProcessIds) {
            try {
                $proc = Get-Process -Id $ownerProcessId -ErrorAction SilentlyContinue
                if ($proc) {
                    Write-Host "  stopping PID $ownerProcessId ($($proc.ProcessName)) on port $port"
                    Stop-Process -Id $ownerProcessId -Force
                }
            } catch {}
        }
    }
    Start-Sleep -Seconds 1
}

function Test-HttpOk {
    param([string]$Url)
    try {
        $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        return [int]$r.StatusCode
    } catch {
        if ($_.Exception.Response) { return [int]$_.Exception.Response.StatusCode }
        return 0
    }
}

function Stop-StartedProcesses {
    param([array]$Processes)
    Write-Host ""
    Write-Host "[start_all] stopping child processes..."
    foreach ($p in $Processes) {
        if ($p -and -not $p.HasExited) {
            try {
                Write-Host "  stopping PID $($p.Id) $($p.ProcessName)"
                Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
            } catch {}
        }
    }
    Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
    Write-Host "[start_all] stopped."
}

Stop-Existing

Set-Location $root
$env:PYTHONPATH = "src"
$children = @()

Write-Host "[start_all] launching Admin :8002 ..."
$admin = Start-Process -FilePath $python `
    -ArgumentList @("-m", "cbas_linebot.cli.run_admin") `
    -WorkingDirectory $root -NoNewWindow -PassThru
$children += $admin
Start-Sleep -Seconds 1

Write-Host "[start_all] launching Bot :8000 ..."
$bot = Start-Process -FilePath $python `
    -ArgumentList @("-m", "cbas_linebot.cli.run_bot") `
    -WorkingDirectory $root -NoNewWindow -PassThru
$children += $bot
Start-Sleep -Seconds 1

Write-Host "[start_all] launching Cloudflare tunnel ..."
$tunnel = Start-Process -FilePath $python `
    -ArgumentList @("$root\scripts\start_tunnel.py", "--port", "8000", "--hostname", "bot.psccbas.com") `
    -WorkingDirectory $root -NoNewWindow -PassThru
$children += $tunnel

Write-Host ""
Write-Host "[start_all] all processes started in this single window."
Write-Host "[start_all] Admin dashboard:"
Write-Host "  Local: http://127.0.0.1:8002"
Write-Host "  LAN  : http://10.72.228.120:8002"
Write-Host "[start_all] LINE webhook:"
Write-Host "  https://bot.psccbas.com/webhook/line-bot"
Write-Host "[start_all] External health:"
Write-Host "  https://bot.psccbas.com/health"
Write-Host ""
Write-Host "[start_all] Press Ctrl+C here to stop Admin/Bot/Tunnel."
Write-Host "[start_all] Child process output will appear below; status summary refreshes every 15 seconds."
Write-Host ""

try {
    while ($true) {
        Start-Sleep -Seconds 15
        $adminAlive = ($admin -and -not $admin.HasExited)
        $botAlive = ($bot -and -not $bot.HasExited)
        $tunnelAlive = ($tunnel -and -not $tunnel.HasExited)
        $localBot = Test-HttpOk "http://127.0.0.1:8000/health"
        $localAdmin = Test-HttpOk "http://127.0.0.1:8002/health"
        $external = Test-HttpOk "https://bot.psccbas.com/health"
        $ts = Get-Date -Format "HH:mm:ss"
        Write-Host "[start_all][$ts] admin(pid=$($admin.Id), alive=$adminAlive, health=$localAdmin) bot(pid=$($bot.Id), alive=$botAlive, health=$localBot) tunnel(pid=$($tunnel.Id), alive=$tunnelAlive) external_health=$external"

        foreach ($p in $children) {
            if ($p -and $p.HasExited) {
                Write-Host "[start_all] WARNING: child PID $($p.Id) $($p.ProcessName) exited with code $($p.ExitCode)"
            }
        }
    }
} finally {
    Stop-StartedProcesses -Processes $children
}
