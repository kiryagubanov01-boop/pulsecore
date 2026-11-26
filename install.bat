@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 install.py %*
) else (
  python install.py %*
)
if %errorlevel%==0 (
  echo PulseCore setup finished.
) else (
  echo Setup failed. Make sure Python 3.10+ is installed.
)
pause
