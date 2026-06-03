$ErrorActionPreference = 'Continue'
Write-Output "=== time ==="
Get-Date -Format 'yyyy-MM-dd HH:mm:ss K'
Write-Output "=== ports ==="
foreach($p in @(8000,8002)){
  Write-Output "--- port $p ---"
  $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
  if($conns){
    foreach($c in $conns){
      $proc = Get-Process -Id $c.OwningProcess -ErrorAction SilentlyContinue
      $cim = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)" -ErrorAction SilentlyContinue
      [PSCustomObject]@{
        LocalAddress=$c.LocalAddress
        LocalPort=$c.LocalPort
        PID=$c.OwningProcess
        ProcessName=$proc.ProcessName
        StartTime=$proc.StartTime
        Path=$proc.Path
        CommandLine=$cim.CommandLine
      } | ConvertTo-Json -Depth 4
    }
  } else { Write-Output "no listener" }
}
Write-Output "=== related processes ==="
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -match 'cbas_linebot|LineBot|run_admin|run_bot|start_cbas|start_all|restart_admin|restart_bot|cloudflared|start_tunnel' } |
  ForEach-Object {
    $proc = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
    [PSCustomObject]@{PID=$_.ProcessId; Name=$_.Name; StartTime=$proc.StartTime; CommandLine=$_.CommandLine} | ConvertTo-Json -Compress -Depth 3
  }
Write-Output "=== health ==="
foreach($url in @('http://127.0.0.1:8000/health','http://127.0.0.1:8002/health')){
  Write-Output "--- $url ---"
  try { Invoke-RestMethod $url -TimeoutSec 5 | ConvertTo-Json -Depth 8 } catch { Write-Output ("ERROR: " + $_.Exception.Message) }
}
Write-Output "=== admin endpoints quick ==="
foreach($url in @('http://127.0.0.1:8002/api/messages/recent','http://127.0.0.1:8002/api/admin/messages/recent','http://127.0.0.1:8002/api/dashboard/state')){
  Write-Output "--- $url ---"
  try { $r=Invoke-WebRequest $url -TimeoutSec 5; Write-Output "status=$($r.StatusCode) len=$($r.Content.Length)"; Write-Output ($r.Content.Substring(0, [Math]::Min(500, $r.Content.Length))) } catch { Write-Output ("ERROR: " + $_.Exception.Message) }
}
