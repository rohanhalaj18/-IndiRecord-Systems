# Setup script for Windows PowerShell
# Usage: powershell -ExecutionPolicy Bypass -File scripts/setup.ps1

Write-Host "=== Land Record Digitization — Stage 0 Setup ===" -ForegroundColor Cyan

# Check env
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example" -ForegroundColor Green
} else {
    Write-Host ".env already exists" -ForegroundColor Yellow
}

# Backend
Write-Host "`nSetting up backend..." -ForegroundColor Cyan
Push-Location backend
if (-not (Test-Path ".venv")) {
    python -m venv .venv
    Write-Host "Created .venv" -ForegroundColor Green
}
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Write-Host "Backend deps installed" -ForegroundColor Green
Pop-Location

# Frontend
Write-Host "`nSetting up frontend..." -ForegroundColor Cyan
Push-Location frontend
npm install
Write-Host "Frontend deps installed" -ForegroundColor Green
Pop-Location

Write-Host "`nDone. Run:" -ForegroundColor Cyan
Write-Host "  backend:  cd backend; .\.venv\Scripts\Activate.ps1; uvicorn app.main:app --reload --port 8000"
Write-Host "  frontend: cd frontend; npm run dev"
Write-Host "  docker:   docker compose up --build"
Write-Host "  health:   curl http://localhost:8000/api/health"
