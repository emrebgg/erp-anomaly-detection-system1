@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "runtime\python.exe" (
  "runtime\python.exe" -m procurement_desktop.launcher --stop %*
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m procurement_desktop.launcher --stop %*
) else (
  echo Uygulama dosyalari eksik.
  pause
  exit /b 1
)
if errorlevel 1 pause
