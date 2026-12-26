@echo off
cd /d "%~dp0"
where python >nul 2>&1
if %errorlevel%==0 (
  python app.py
) else (
  py app.py
)
pause
