@echo off
cd /d "%~dp0"
call .venv\Scripts\python.exe -u verify_milestones_1_and_2.py
pause
