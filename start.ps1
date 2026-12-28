$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
Write-Host "Starting CreatorKit on http://localhost:8765 ..." -ForegroundColor Cyan
Start-Process "http://localhost:8765"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --reload
