# One-time local setup (Windows PowerShell). Run from the project root:  .\scripts\setup.ps1
# Prerequisites: Python 3.12, Node 20+, PostgreSQL 18 with role/database created (see README §3).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = "C:\Users\$env:USERNAME\AppData\Local\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = "py -3.12" }

Write-Host "== Backend venv + packages"
if (-not (Test-Path "$root\backend\.venv")) { & $py -m venv "$root\backend\.venv" }
& "$root\backend\.venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "$root\backend\requirements.txt"

if (-not (Test-Path "$root\backend\.env")) { Write-Warning "backend\.env missing - copy .env.example and fill in DATABASE_URL / JWT_SECRET"; exit 1 }

Write-Host "== Database migrations (main + test)"
Push-Location "$root\backend"
& .\.venv\Scripts\alembic.exe upgrade head
$env:ALEMBIC_DATABASE_URL = ((Get-Content .env | Where-Object { $_ -match '^TEST_DATABASE_URL=' }) -replace '^TEST_DATABASE_URL=', '')
if ($env:ALEMBIC_DATABASE_URL) { & .\.venv\Scripts\alembic.exe upgrade head }
Remove-Item Env:ALEMBIC_DATABASE_URL -ErrorAction SilentlyContinue

Write-Host "== Seed fictional sample data (resets POC tables in the main POC database only)"
& .\.venv\Scripts\python.exe ..\database\seed\seed.py --reset
Pop-Location

Write-Host "== Frontend packages"
Push-Location "$root\frontend"; npm install --no-fund --no-audit; Pop-Location
Write-Host "Setup complete. Start with .\scripts\start-backend.ps1 and .\scripts\start-frontend.ps1"
