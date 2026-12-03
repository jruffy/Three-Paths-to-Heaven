@echo off
setlocal
cd /d "%~dp0"
set "GAME_PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%GAME_PYTHON%" (
    echo Project Python environment not found: "%GAME_PYTHON%"
    echo Follow the setup steps in README.md, then run this file again.
    pause
    exit /b 1
)

"%GAME_PYTHON%" main.py
if errorlevel 1 (
    echo.
    echo The game closed with an error. Read the message above.
    pause
)
