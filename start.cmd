@echo off
cd /d "%~dp0"
if not exist ".venv\setup-ok" (
  powershell -NoProfile -ExecutionPolicy Bypass -File setup.ps1
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -m voiceapp.app
if errorlevel 1 pause
