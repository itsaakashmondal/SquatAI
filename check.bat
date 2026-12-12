@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe check_project.py
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Check failed. Run setup.bat first or inspect the errors above.
pause
exit /b 1
