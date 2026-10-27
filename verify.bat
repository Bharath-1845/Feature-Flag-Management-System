@echo off
cd /d "%~dp0backend"
call .venv\Scripts\python.exe -u verify_week_4.py
pause

