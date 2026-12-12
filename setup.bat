@echo off
cd /d "%~dp0"
python -c "import sys, struct; sys.exit(0 if sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8 else 1)"
if errorlevel 1 goto fail
python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Setup complete. Run check.bat.
pause
exit /b 0
:fail
echo Setup failed. Ensure 64-bit Python 3.12 is installed and internet is available.
pause
exit /b 1
