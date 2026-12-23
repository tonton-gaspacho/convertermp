@echo off
cd /d "%~dp0"
if exist "backend\.venv\Scripts\python.exe" (
    "backend\.venv\Scripts\python.exe" launch_local.py
) else (
    python launch_local.py
)
