# Start LeadPilot Backend & Frontend (Windows PowerShell)
$Root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; `$env:PYTHONPATH='$Root\backend;$Root'; & '$Root\backend\.venv\Scripts\uvicorn.exe' app.main:app --reload --port 8001"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev"
