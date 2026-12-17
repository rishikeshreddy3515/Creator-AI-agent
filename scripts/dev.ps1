$root = Split-Path -Parent $PSScriptRoot
Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\apps\api'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
Write-Host "Starting Vite React frontend on http://localhost:5173 ..."
Set-Location "$root\apps\web"
npm run dev
