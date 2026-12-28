@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv-studio\Scripts\python.exe" (
    echo Install 64-bit Python 3.12, then follow the setup steps in STUDIO.md.
    pause
    exit /b 1
)
".venv-studio\Scripts\python.exe" -m gregg.studio %*
if errorlevel 1 (
    echo See STUDIO.md for help with setup.
    pause
    exit /b 1
)
