@echo off
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo Run scripts\install_windows.bat first.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
ollama list >nul 2>&1
if errorlevel 1 (
    start "Ollama" cmd /c "ollama serve"
)
start "Sathish AI Server" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8765"
timeout /t 4 /nobreak >nul
start "" "http://127.0.0.1:8765"
