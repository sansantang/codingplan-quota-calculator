@echo off
chcp 65001 >nul
title API Quota Monitor
color 0A

echo.
echo ===========================================
echo    API Quota Monitor
echo ===========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [!] Error: Python not found
    echo     Please install Python and add to PATH
    pause
    exit /b 1
)

echo [INFO] Enter API requests in last 5 hours
echo        Or press Enter for interactive mode
echo.
set /p USAGE=Enter 5h usage:

echo.

if "%USAGE%"=="" (
    echo [*] Launching interactive mode...
    python "%~dp0api_quota_monitor.py"
) else (
    echo [*] Recording usage: %USAGE%
    python "%~dp0api_quota_monitor.py" %USAGE%
)

echo.
echo ===========================================
echo    Done
echo ===========================================
pause
