$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root "logs\demo-pids.json"
if (-not (Test-Path $PidFile)) { Write-Host "No saved demo process IDs found."; exit 0 }
$Saved = Get-Content $PidFile -Raw | ConvertFrom-Json
foreach ($Id in @($Saved.api, $Saved.web)) {
    if ($Id) {
        $Process = Get-Process -Id ([int]$Id) -ErrorAction SilentlyContinue
        if ($Process) { Stop-Process -Id ([int]$Id) -Force; Write-Host "Stopped process $Id" }
    }
}
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Local demo services stopped."
