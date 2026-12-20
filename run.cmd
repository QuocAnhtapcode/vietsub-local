@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=%~dp0venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Hay chay setup.cmd truoc.
  pause
  exit /b 1
)
if not exist "%~dp0output" mkdir "%~dp0output"
if not exist "%~dp0.tmp" mkdir "%~dp0.tmp"
set "TEMP=%~dp0.tmp"
set "TMP=%TEMP%"
set "HF_HOME=%~dp0models\.cache"
"%PY%" -B backend\server.py
if errorlevel 1 pause
