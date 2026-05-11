param(
    [string]$BotUrl = "http://127.0.0.1:8000",
    [string]$AdminUrl = "http://127.0.0.1:8002"
)

$ErrorActionPreference = "Stop"

function Check-Json($Name, $Url, $Method = "GET") {
    try {
        if ($Method -eq "POST") {
            $r = Invoke-RestMethod -Uri $Url -Method Post
        } else {
            $r = Invoke-RestMethod -Uri $Url -Method Get
        }
        [PSCustomObject]@{ Name=$Name; Ok=$true; Detail=($r | ConvertTo-Json -Compress -Depth 5) }
    } catch {
        [PSCustomObject]@{ Name=$Name; Ok=$false; Detail=$_.Exception.Message }
    }
}

$checks = @()
$checks += Check-Json "Bot health + monitor scheduler" "$BotUrl/health"
$checks += Check-Json "Admin health" "$AdminUrl/health"
$checks += Check-Json "Dashboard modules" "$AdminUrl/api/dashboard/modules"
$checks += Check-Json "Orders API" "$AdminUrl/api/orders?limit=3"
$checks += Check-Json "Quota recent API" "$AdminUrl/api/quota/recent?days=14"
$checks += Check-Json "Quota summary API" "$AdminUrl/api/quota/summary?days=14"
$checks += Check-Json "Monitors status API" "$AdminUrl/api/monitors/status?limit=5"
$checks += Check-Json "133008 dry-run check" "$AdminUrl/api/monitors/133008/check?notify=false&dry_run=true" "POST"
$checks += Check-Json "105070 dry-run check" "$AdminUrl/api/monitors/105070/check?notify=false&dry_run=true" "POST"
$checks += Check-Json "Messages API" "$AdminUrl/api/messages?limit=3"

$checks | Format-Table -AutoSize Name, Ok, Detail

if ($checks | Where-Object { -not $_.Ok }) {
    Write-Host "`n[uat_preflight] FAILED" -ForegroundColor Red
    exit 1
}
Write-Host "`n[uat_preflight] OK" -ForegroundColor Green
