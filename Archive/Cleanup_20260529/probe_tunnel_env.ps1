$envPath='D:\Claude_Code\Hermes\LineBot\.env'
Write-Output '--- env/token presence ---'
if(Test-Path $envPath){
  $keys=@('CLOUDFLARED_TUNNEL_TOKEN','TUNNEL_TOKEN')
  foreach($k in $keys){
    $line=Get-Content $envPath | Where-Object { $_ -match "^\s*$k\s*=" } | Select-Object -First 1
    if($line){ $v=($line -split '=',2)[1].Trim().Trim('"').Trim("'"); Write-Output "$k present length=$($v.Length)" } else { Write-Output "$k missing" }
  }
}else{ Write-Output '.env missing' }
