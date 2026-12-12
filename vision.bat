@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run setup.bat first. & pause & exit /b 1)
set /p "VIDEO=Enter full video path without quotes: "
set /p "OUT=Enter a new output folder name: "
.venv\Scripts\python.exe video_processor.py "%VIDEO%" "%OUT%"
pause
