@echo off
setlocal
cd /d "%~dp0"

echo ==================================================
echo   WeaveID - Automated First-Time Setup & Launcher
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

REM 1. Extract private transfer ZIP only if required assets are missing
if not exist "backend\weaveid.db" (
    if exist "WeaveID_Private_DB_and_Models.zip" (
        echo [INFO] Extracting WeaveID_Private_DB_and_Models.zip ...
        python -c "import shutil,tempfile,zipfile; from pathlib import Path; r=Path('.').resolve(); t=Path(tempfile.mkdtemp()); z=zipfile.ZipFile('WeaveID_Private_DB_and_Models.zip'); [(_ for _ in () if not str((t/i.filename).resolve()).startswith(str(t))) for i in z.infolist()]; z.extractall(t); shutil.copy2(t/'backend'/'weaveid.db', r/'backend'/'weaveid.db'); [shutil.copy2(f, (r/f.relative_to(t)).parent.mkdir(parents=True,exist_ok=True) or r/f.relative_to(t)) for sub in ('backend/storage','models/dinov2-small') if (t/sub).exists() for f in (t/sub).rglob('*') if f.is_file()]; shutil.rmtree(t, ignore_errors=True)"
        if errorlevel 1 (
            echo [ERROR] Failed to extract WeaveID_Private_DB_and_Models.zip
            exit /b 1
        )
    ) else (
        echo [WARN] backend\weaveid.db and WeaveID_Private_DB_and_Models.zip not found.
    )
) else (
    echo [OK] Existing backend\weaveid.db preserved.
)

REM 2. Verify .env exists without overwriting it
if not exist ".env" (
    echo [WARN] .env not found in project root. Copy your shared .env here before starting.
) else (
    echo [OK] Existing .env preserved.
)

REM 3. Create virtualenv and install backend deps only if .venv is missing
if not exist ".venv\Scripts\python.exe" (
    echo [INFO] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 exit /b 1
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
    if errorlevel 1 exit /b 1
) else (
    echo [OK] Existing .venv preserved.
)

REM 4. Install frontend dependencies only if node_modules missing, build if dist missing
if not exist "frontend\node_modules" (
    echo [INFO] Installing frontend npm dependencies...
    pushd frontend
    call npm ci
    if errorlevel 1 (
        popd
        exit /b 1
    )
    popd
)

if not exist "frontend\dist\index.html" (
    echo [INFO] Building frontend production bundle...
    pushd frontend
    call npm run build
    if errorlevel 1 (
        popd
        exit /b 1
    )
    popd
)

REM 5. Run readiness check and start WeaveID
call check_weaveid.bat
if errorlevel 1 exit /b 1

call start_weaveid.bat %*
exit /b %ERRORLEVEL%
