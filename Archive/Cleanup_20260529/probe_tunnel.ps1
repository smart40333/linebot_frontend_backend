Write-Output '--- external health ---'
try{
  Invoke-RestMethod 'https://bot.psccbas.com/health' -TimeoutSec 15 | ConvertTo-Json -Depth 6
} catch {
  Write-Output ('ERROR: '+$_.Exception.Message)
}
Write-Output '--- external webhook GET/HEAD-ish ---'
try{
  $r=Invoke-WebRequest 'https://bot.psccbas.com/webhook/line-bot' -Method GET -TimeoutSec 15
  Write-Output "status=$($r.StatusCode) len=$($r.Content.Length)"
} catch {
  if($_.Exception.Response){ Write-Output ('HTTP '+[int]$_.Exception.Response.StatusCode+' '+$_.Exception.Message) } else { Write-Output ('ERROR: '+$_.Exception.Message) }
}
Write-Output '--- cloudflared proc ---'
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'cloudflared|start_tunnel' } | ForEach-Object {
  $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
  [PSCustomObject]@{PID=$_.ProcessId;Name=$_.Name;StartTime=$p.StartTime;CommandLine=$_.CommandLine} | ConvertTo-Json -Compress
}
Write-Output '--- cf log tail ---'
$log='D:\Claude_Code\Hermes\LineBot\logs\cf_tunnel.log'
if(Test-Path $log){Get-Content $log -Tail 80}else{Write-Output 'no cf_tunnel.log'}
