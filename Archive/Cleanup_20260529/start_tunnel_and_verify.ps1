$ErrorActionPreference='Stop'
$root='D:\Claude_Code\Hermes\LineBot'
$python='D:\miniconda3\envs\cbasenv\python.exe'
Set-Location $root
Write-Output "=== before cloudflared ==="
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'cloudflared|start_tunnel.py' } | ForEach-Object { [PSCustomObject]@{PID=$_.ProcessId;Name=$_.Name;CommandLine=$_.CommandLine} | ConvertTo-Json -Compress }
Write-Output "=== start tunnel ==="
$arg='/K cd /D "'+$root+'" && "'+$python+'" scripts\start_tunnel.py --port 8000 --hostname bot.psccbas.com'
$p=Start-Process -FilePath 'cmd.exe' -ArgumentList $arg -WorkingDirectory $root -WindowStyle Minimized -PassThru
Write-Output "wrapper_pid=$($p.Id)"
Start-Sleep -Seconds 8
Write-Output "=== after cloudflared ==="
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'cloudflared|start_tunnel.py' } | ForEach-Object {
  $proc=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
  [PSCustomObject]@{PID=$_.ProcessId;Name=$_.Name;StartTime=$proc.StartTime;CommandLine=$_.CommandLine} | ConvertTo-Json -Compress
}
Write-Output "=== local/external health ==="
foreach($url in @('http://127.0.0.1:8000/health','http://127.0.0.1:8002/health','https://bot.psccbas.com/health')){
  Write-Output "--- $url ---"
  try{ Invoke-RestMethod $url -TimeoutSec 15 | ConvertTo-Json -Depth 6 } catch { Write-Output ('ERROR: '+$_.Exception.Message) }
}
Write-Output "=== cf log tail ==="
Get-Content (Join-Path $root 'logs\cf_tunnel.log') -Tail 80
