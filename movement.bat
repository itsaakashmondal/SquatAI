@echo off
cd /d "%~dp0"
set /p "video=Enter original video path without quotes: "
set /p "landmarks=Enter landmarks.json path without quotes: "
set /p "output=Enter new output folder name: "
.venv\Scripts\python.exe movement.py "%video%" "%landmarks%" "%output%"
if errorlevel 1 echo Processing failed. See error above.
pause
