$patterns = @(
  'cbas_linebot.cli.run_bot',
  'cbas_linebot.cli.run_admin',
  'C:\Py_Project\ON_THE_WAY\cbas_monitor.py',
  'C:\Py_Project\ON_THE_WAY_105070\cbas_monitor_105070.py'
)
Get-CimInstance Win32_Process |
  Where-Object {
    $cl = $_.CommandLine
    foreach ($p in $patterns) {
      if ($cl -like "*$p*") { return $true }
    }
    return $false
  } |
  Select-Object ProcessId, Name, CreationDate, CommandLine |
  ConvertTo-Json -Depth 3
