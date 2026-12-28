@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
".venv-studio\Scripts\python.exe" -m preview.combined
if errorlevel 1 pause
