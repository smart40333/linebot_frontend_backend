# Kill all dev processes spawned by start_all.ps1.

Write-Host "[stop_all] killing cloudflared.exe..."
Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force

Write-Host "[stop_all] killing python.exe processes that hold ports 8000 / 8002..."
foreach ($port in @(8000, 8002)) {
    $ownerProcessIds = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($ownerProcessId in $ownerProcessIds) {
        try {
            $proc = Get-Process -Id $ownerProcessId -ErrorAction SilentlyContinue
            if ($proc) {
                Write-Host "  killing PID $ownerProcessId ($($proc.ProcessName)) on port $port"
                Stop-Process -Id $ownerProcessId -Force
            }
        } catch {}
    }
}

Write-Host "[stop_all] done."
