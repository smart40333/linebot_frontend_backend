Write-Output '--- admin messages raw ---'
try{
  $r=Invoke-WebRequest 'http://127.0.0.1:8002/api/messages?limit=2' -TimeoutSec 10
  Write-Output "status=$($r.StatusCode) len=$($r.Content.Length)"
  Write-Output $r.Content
} catch { Write-Output ('ERROR: '+$_.Exception.Message) }
Write-Output '--- external webhook invalid-signature smoke ---'
try{
  $r=Invoke-WebRequest 'https://bot.psccbas.com/webhook/line-bot' -Method POST -Body '{"events":[]}' -Headers @{'X-Line-Signature'='bad'; 'Content-Type'='application/json'} -TimeoutSec 15
  Write-Output "status=$($r.StatusCode) len=$($r.Content.Length) body=$($r.Content)"
} catch { if($_.Exception.Response){Write-Output ('HTTP '+[int]$_.Exception.Response.StatusCode+' '+$_.Exception.Message)}else{Write-Output ('ERROR: '+$_.Exception.Message)} }
