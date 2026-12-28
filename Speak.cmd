@echo off
cd /d "%~dp0"
if not exist ".venv-studio\Scripts\pythonw.exe" (
    echo Install the Studio runtime first. See docs\SPEECH.md.
    pause
    exit /b 1
)
start "" ".venv-studio\Scripts\pythonw.exe" -m gregg.speech
