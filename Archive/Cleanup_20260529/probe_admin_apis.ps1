$urls=@(
 'http://127.0.0.1:8002/api/messages?limit=20',
 'http://127.0.0.1:8002/api/tasks?limit=20',
 'http://127.0.0.1:8002/api/identity/unbound',
 'http://127.0.0.1:8002/api/identity/pending',
 'http://127.0.0.1:8002/api/system/overview-watch'
)
foreach($u in $urls){
  Write-Output "--- $u ---"
  try{
    Invoke-RestMethod $u -TimeoutSec 20 | ConvertTo-Json -Depth 8
  } catch {
    Write-Output ('ERROR: '+$_.Exception.Message)
  }
}
