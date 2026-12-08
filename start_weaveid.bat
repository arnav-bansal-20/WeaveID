@echo off
setlocal
cd /d "%~dp0"
echo ==================================================
echo   WeaveID - Starting Unified Marketplace Server
echo ==================================================
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Python virtualenv not found at .venv\Scripts\python.exe
    exit /b 1
)
".venv\Scripts\python.exe" -m backend.scripts.manage_servers start %*
exit /b %ERRORLEVEL%
