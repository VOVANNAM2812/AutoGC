@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\pythonw.exe" (
    start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0desktop_app.py"
    exit /b
)
echo Khong tim thay Python trong .venv.
echo Hay cai dat theo README.md, sau do mo lai start_gui.bat.
pause
exit /b 1
