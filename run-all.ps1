param(
    [string]$BackendCmd = "",
    [string]$FrontendCmd = ""
)

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendPath = Join-Path $root "backend"
$frontendPath = Join-Path $root "frontend"

if (-not $BackendCmd) {
    $BackendCmd = "python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"
}

if (-not $FrontendCmd) {
    $FrontendCmd = "npm run dev"
}

Write-Host "Starting backend in a new terminal..." -ForegroundColor Cyan
Start-Process -FilePath "powershell" -ArgumentList "-NoExit", "-Command", "cd `"$backendPath`"; $BackendCmd"

Write-Host "Starting frontend in a new terminal..." -ForegroundColor Cyan
Start-Process -FilePath "powershell" -ArgumentList "-NoExit", "-Command", "cd `"$frontendPath`"; $FrontendCmd"

Write-Host "Backend: http://localhost:8000" -ForegroundColor Green
Write-Host "Frontend: http://localhost:9002" -ForegroundColor Green
