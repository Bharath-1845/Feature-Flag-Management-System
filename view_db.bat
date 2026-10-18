@echo off
cd /d "%~dp0backend"
call .venv\Scripts\python.exe -u view_db.py
pause
