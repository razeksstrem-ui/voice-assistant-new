@echo off
cd /d "%~dp0"

if not exist venv (
    echo [1/3] Creating venv...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: python not found or venv failed.
        pause
        exit /b 1
    )
)

echo [2/3] Installing dependencies...
call venv\Scripts\activate.bat
pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo ERROR: pip install failed. See errors above.
    pause
    exit /b 1
)

echo [3/3] Starting server...
echo.
echo Open in Chrome or Edge: http://127.0.0.1:8000
echo.
uvicorn backend.main:app --host 127.0.0.1 --port 8000
pause