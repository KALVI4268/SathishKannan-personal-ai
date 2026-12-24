@echo off
setlocal
cd /d "%~dp0.."
where py >nul 2>&1
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 (
    echo Python 3.10 or newer is required.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Dependency installation failed.
    pause
    exit /b 1
)
if not exist data mkdir data
echo.
echo Installation complete.
echo Install Ollama from https://ollama.com/download
echo Then run scripts\launch_windows.bat
pause
