$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "AI Newsroom Video Factory - local demo" -ForegroundColor Cyan
Write-Host "This starts services on this PC only (127.0.0.1)." -ForegroundColor Gray

$PythonLauncher = Get-Command py -ErrorAction SilentlyContinue
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    if (-not $PythonLauncher) { throw "Python 3.11+ is required. Install Python, then run this file again." }
    & py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create the Python virtual environment." }
}
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "Virtual environment Python was not found." }

& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
& $Python -m pip install -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Backend dependency installation failed." }

New-Item -ItemType Directory -Force -Path "logs" | Out-Null
foreach ($port in @(8000, 8080)) {
    $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listener) { throw "Port $port is already in use. Close the existing service or change its port before continuing." }
}

$Api = Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000") -PassThru -WindowStyle Hidden -RedirectStandardOutput "$Root\logs\api.log" -RedirectStandardError "$Root\logs\api-error.log"
$Web = Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList @("-m", "http.server", "8080", "--bind", "127.0.0.1", "--directory", "frontend") -PassThru -WindowStyle Hidden -RedirectStandardOutput "$Root\logs\web.log" -RedirectStandardError "$Root\logs\web-error.log"
@{ api = $Api.Id; web = $Web.Id } | ConvertTo-Json | Set-Content -Encoding UTF8 "logs\demo-pids.json"

$Healthy = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    try {
        $Health = Invoke-RestMethod "http://127.0.0.1:8000/api/health" -TimeoutSec 2
        if ($Health.status -eq "ok") { $Healthy = $true; break }
    } catch { }
}
if (-not $Healthy) {
    Write-Warning "The API did not become ready. Check logs\api-error.log."
    throw "Local demo startup failed."
}

$Ffmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $Ffmpeg) { Write-Warning "FFmpeg was not found. Dashboard and project editing can be tested, but MP4 rendering needs FFmpeg." }
else { Write-Host "FFmpeg detected." -ForegroundColor Green }

Write-Host "API:       http://127.0.0.1:8000/api/health" -ForegroundColor Green
Write-Host "Dashboard: http://127.0.0.1:8080" -ForegroundColor Green
Start-Process "http://127.0.0.1:8080"
Write-Host "To stop both services, run .\stop-demo.ps1" -ForegroundColor Yellow
