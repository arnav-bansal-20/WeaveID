@echo off
setlocal
cd /d "%~dp0"
echo ==================================================
echo   WeaveID - Safely Stopping Marketplace Processes
echo ==================================================
echo [TIP] End any active Lyzr voice conversations in your browser first (click End Voice) to avoid orphaned LiveKit sessions.
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtualenv not found at .venv\Scripts\python.exe
    exit /b 1
)
".venv\Scripts\python.exe" -m backend.scripts.manage_servers stop
exit /b %ERRORLEVEL%
