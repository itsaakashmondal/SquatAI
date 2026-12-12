@echo off
cd /d "%~dp0"
set /p "movement=Enter movement.json path without quotes: "
set /p "output=Enter new output folder name: "
set "lift=unknown"
set /p "lift=Lift type (low_bar only if confirmed; otherwise unknown): "
.venv\Scripts\python.exe assessment.py "%movement%" "%output%" --lift-type "%lift%"
if errorlevel 1 echo Assessment failed. See error above.
pause
