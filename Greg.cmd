@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHON=.venv-studio\Scripts\python.exe"
if exist "%PYTHON%" goto launch
echo Greg needs 64-bit Python 3.12 and an internet connection for first setup.
echo This installs the desktop app dependencies in this folder. Speak models are optional.
choice /M "Set up Greg now"
if errorlevel 2 exit /b 0
py -3.12 -c "import struct; assert struct.calcsize('P') == 8" || goto failed
py -3.12 -m venv .venv-studio || goto failed
"%PYTHON%" -m pip install -r requirements\studio.txt || goto failed
"%PYTHON%" -m pip check || goto failed
:launch
"%PYTHON%" -m preview.combined
if not errorlevel 1 exit /b 0
:failed
echo Greg could not start. See Greg-Setup.txt for setup and repair steps.
pause
exit /b 1
