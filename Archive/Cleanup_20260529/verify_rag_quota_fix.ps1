$ErrorActionPreference='Continue'
Write-Output '=== health ==='
foreach($url in @('http://127.0.0.1:8000/health','http://127.0.0.1:8002/health','https://bot.psccbas.com/health')){
  Write-Output "--- $url ---"
  try { Invoke-RestMethod $url -TimeoutSec 15 | ConvertTo-Json -Depth 5 } catch { Write-Output ('ERROR: '+$_.Exception.Message) }
}
Write-Output '=== rag candidates ==='
try{
  $rows=(Invoke-RestMethod 'http://127.0.0.1:8002/api/faq/learning-candidates?limit=20&draft=false&mode=context' -TimeoutSec 20).rows
  Write-Output ('count='+$rows.Count)
  $quota=$rows | Where-Object { $_.Question -match '額度|有嗎|可以給|能給|幾張|留多久|保留多久' -or $_.SampleTaskType -eq 'quota' }
  Write-Output ('quota_like_count='+($quota.Count))
  $rows | Select-Object -First 8 CandidateID,Question,SampleTaskType,LastSeenAt | ConvertTo-Json -Depth 4
} catch { Write-Output ('ERROR: '+$_.Exception.Message) }
Write-Output '=== classifier model smoke via python ==='
cmd.exe /C "cd /D D:\Claude_Code\Hermes\LineBot && set PYTHONPATH=src && D:\miniconda3\envs\cbasenv\python.exe -c ""from cbas_linebot.core.config import settings; print(settings.openai_classifier_model)"""
