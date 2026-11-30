@echo off
title Pablo Job Company
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo.
  echo  Python is not installed.
  echo  Install it from https://www.python.org/downloads/  ^(tick "Add python.exe to PATH"^)
  echo  then double-click run_office.bat again.
  echo.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo  First run: creating the office's own Python folder...
  %PY% -m venv .venv
  if errorlevel 1 ( echo Could not create .venv & pause & exit /b 1 )
)

if not exist ".venv\installed_v2.ok" (
  echo  Installing the office tools. This takes a few minutes the first time...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 ( echo. & echo  Install failed. Check your internet and try again. & pause & exit /b 1 )
  echo ok> ".venv\installed_v2.ok"
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo  Tip: for the best captions install full FFmpeg once:  winget install Gyan.FFmpeg
  echo  ^(The office still works without it, using a built-in ffmpeg with simpler captions.^)
  echo.
)

".venv\Scripts\python.exe" -m clip_office.server
echo.
echo  The office has stopped. If there is error text above, copy it and send it to Claude.
echo  (Errors are also saved in the logs folder.)
pause
