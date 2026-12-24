@echo off
setlocal
cd /d "%~dp0.."
if not exist .venv\Scripts\activate.bat (
    echo Run scripts\install_windows.bat first.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements-dev.txt
python -m pytest -q
pause
