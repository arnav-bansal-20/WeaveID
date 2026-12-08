@echo off
setlocal
cd /d "%~dp0"
echo ==================================================
echo   WeaveID - Safe First-Time Setup
echo ==================================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH. Install Python 3.11+ first.
    exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not on PATH. Install Node.js 20+ first.
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [STEP 0/4] Creating Python virtual environment at .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create .venv virtual environment.
        exit /b 1
    )
    echo [STEP 0b/4] Installing backend Python dependencies from backend\requirements.txt ...
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install backend Python dependencies.
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m backend.scripts.manage_servers setup %*
exit /b %ERRORLEVEL%
