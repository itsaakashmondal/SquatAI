@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Run setup.bat first.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.maxUploadSize 100 --browser.gatherUsageStats false
pause
