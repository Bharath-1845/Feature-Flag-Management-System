(.venv) PS V:\OneDrive\Desktop\Feature Flag Management System> cd backend                       
(.venv) PS V:\OneDrive\Desktop\Feature Flag Management System\backend> .\.venv\Scripts\python view_db.py
V:\OneDrive\Desktop\Feature Flag Management System\backend\.venv\Scripts\python.exe: can't open file 'V:\\OneDrive\\Desktop\\Feature Flag Management System\\backend\\view_db.py': [Errno 2] No such file or directory
(.venv) PS V:\OneDrive\Desktop\Feature Flag Management System\backend> @echo off
cd /d "%~dp0backend"
echo Starting Feature Flag Management System Backend...
echo Interactive API Docs: http://127.0.0.1:8000/docs
echo Health Check: http://127.0.0.1:8000/health
call .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
pause
