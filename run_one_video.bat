@echo off
rem Drag a video file onto this icon to clip it with the Gameplay-only layout (no web page).
cd /d "%~dp0"
if "%~1"=="" ( echo Drag a video file onto this file. & pause & exit /b 1 )
".venv\Scripts\python.exe" -m clip_office.cli "%~1" --layout fill
pause
