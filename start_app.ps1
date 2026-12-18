$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

Write-Host "Starting Gym Membership Manager Backend (FastAPI on :8000)..." -ForegroundColor Cyan
Start-Process powershell -WorkingDirectory $backendDir -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", "python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting Gym Membership Manager Frontend (Vite on :5173)..." -ForegroundColor Cyan
Start-Process powershell -WorkingDirectory $frontendDir -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", "npm.cmd run dev -- --host 127.0.0.1 --port 5173"

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"

Write-Host "App URLs:" -ForegroundColor Green
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  Backend API Docs: http://127.0.0.1:8000/docs"
