@echo off
chcp 65001 >nul
echo ========================================
echo   Quan Ly Cua Hang - Offline Mode
echo ========================================
echo.
echo Starting server at http://127.0.0.1:8000
echo Press Ctrl+C to stop
echo.
cd /d "%~dp0"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
