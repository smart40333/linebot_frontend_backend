$ErrorActionPreference = "Stop"
$root = "D:\Claude_Code\Hermes\LineBot"
$python = "D:\miniconda3\envs\cbasenv\python.exe"

Write-Host "[restart_bot_only] stopping process on port 8000..."
$pids = Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique
foreach ($pidToStop in $pids) {
    $proc = Get-Process -Id $pidToStop -ErrorAction SilentlyContinue
    if ($proc) {
        Write-Host "  stopping PID $pidToStop ($($proc.ProcessName))"
        Stop-Process -Id $pidToStop -Force
    }
}
Start-Sleep -Seconds 1

if (-not (Test-Path $python)) { throw "Python not found: $python" }
if (-not (Test-Path $root)) { throw "Project root not found: $root" }

$cmd = "`$Host.UI.RawUI.WindowTitle='CBAS bot :8000'; cd '$root'; `$env:PYTHONPATH='src'; & '$python' -m cbas_linebot.cli.run_bot"
Write-Host "[restart_bot_only] starting bot..."
Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoExit", "-Command", $cmd)
Start-Sleep -Seconds 3

$listen = Get-NetTCPConnection -State Listen -LocalPort 8000 -ErrorAction SilentlyContinue
if (-not $listen) { throw "Bot did not start listening on port 8000" }
$listen | Select-Object LocalPort, OwningProcess | Format-List
