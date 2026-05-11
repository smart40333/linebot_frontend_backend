$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = "D:\miniconda3\envs\cbasenv\python.exe"
$port = 8002
$log = Join-Path $root "logs\admin.log"

if (-not (Test-Path $python)) { throw "Python not found: $python" }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $log) | Out-Null

Write-Host "[restart_admin_only] stopping process on port $port..."
$connections = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
$ownerProcessIds = @($connections | Select-Object -ExpandProperty OwningProcess -Unique)
foreach ($ownerProcessId in $ownerProcessIds) {
    if ($ownerProcessId -and $ownerProcessId -ne 0) {
        $proc = Get-Process -Id $ownerProcessId -ErrorAction SilentlyContinue
        if ($proc) {
            Write-Host "  stopping PID $ownerProcessId ($($proc.ProcessName))"
            Stop-Process -Id $ownerProcessId -Force
        }
    }
}

Start-Sleep -Milliseconds 800
$still = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if ($still) { throw "Port $port is still occupied" }

Write-Host "[restart_admin_only] starting admin..."
$env:PYTHONPATH = "src"
Start-Process -FilePath $python `
    -WorkingDirectory $root `
    -ArgumentList @("-m", "cbas_linebot.cli.run_admin") `
    -WindowStyle Hidden

Start-Sleep -Seconds 2
$listening = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
if (-not $listening) {
    Write-Host "[restart_admin_only] admin did not start listening yet; check logs/admin_stdout.log and logs/admin_stderr.log"
    exit 1
}
$listening | Select-Object LocalPort, OwningProcess | Format-List
