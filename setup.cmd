@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "ROOT=%CD%"
set "HF_HOME=%ROOT%\models\.cache"
if not exist "output" mkdir "output"
set "PY=%ROOT%\venv\Scripts\python.exe"
set HF_HUB_DISABLE_TELEMETRY=1
set UV_HTTP_TIMEOUT=600
set PYTHONUTF8=1
if not exist "%SystemRoot%\System32\msvcp140.dll" (
  echo Thieu Visual C++ Redistributable. Cai tu https://aka.ms/vs/17/release/vc_redist.x64.exe roi chay lai.
  goto fail
)
if not exist "%PY%" (
  python -m venv "%ROOT%\venv" || goto fail
)
where uv >nul 2>&1
if errorlevel 1 (
  "%PY%" -m ensurepip || goto fail
  "%PY%" -m pip install --only-binary :all: -r requirements.txt || goto fail
) else (
  uv pip install --python "%PY%" --only-binary :all: -r requirements.txt || goto fail
)
echo Tai cong cu va model con thieu, khoang 17 GB neu tai tu dau.
"%PY%" -B backend\download.py || goto fail
"%PY%" -B -c "import sys; sys.path.insert(0,'backend'); import runtime; from video.ffmpeg import binary; print(binary('ffmpeg'),binary('ffprobe')); print(runtime.LLAMA); sys.exit(0 if runtime.LLAMA.is_file() else 'Thieu llama-server.exe. Kiem tra LLAMA_SERVER.')" || goto fail
echo Hoan tat. Mo run.cmd de bat dau.
pause
exit /b 0
:fail
echo Cai dat chua hoan tat. Kiem tra thong bao phia tren.
pause
exit /b 1
