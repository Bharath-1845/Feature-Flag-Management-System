@echo off
cd /d "%~dp0"
echo Starting Feature Flag Management System Backend...
echo Interactive API Docs: http://127.0.0.1:8000/docs
echo Health Check: http://127.0.0.1:8000/health
call .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
pause
