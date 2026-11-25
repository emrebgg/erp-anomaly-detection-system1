@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist "runtime\python.exe" (
  "runtime\python.exe" -m procurement_desktop.launcher %*
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m procurement_desktop.launcher %*
) else (
  echo Uygulama dosyalari eksik. Windows ZIP paketini tamamen bir klasore cikarin.
  pause
  exit /b 1
)
set "cerno_exit=%errorlevel%"
if not "%cerno_exit%"=="0" pause
exit /b %cerno_exit%
