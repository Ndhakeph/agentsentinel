@echo off
REM AgentSentinel demo in the browser, for Windows. Double-click this file.
REM Needs Python 3.8 or newer. No internet, no API key, no installs.
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if not exist "%~dp0agent.py" goto notextracted

set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY=python"
)
if not defined PY goto nopython

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)"
if errorlevel 1 goto oldpython

echo.
echo  Starting AgentSentinel. Your browser will open in a moment.
echo  Keep this window open during the demo. Close it to stop.
echo.
%PY% webui.py %*
echo.
pause
exit /b 0

:nopython
echo.
echo  Python was not found on this computer.
echo  Install it from https://www.python.org/downloads/  (tick "Add python.exe to PATH"),
echo  or run this in a terminal:   winget install Python.Python.3.12
echo  Then double-click ui.bat again.
echo.
pause
exit /b 1

:oldpython
echo.
echo  This Python is older than 3.8. Install a newer one from https://www.python.org/downloads/
echo.
pause
exit /b 1

:notextracted
echo.
echo  The demo files are missing next to this .bat file.
echo  If you opened the zip directly, right-click it, choose "Extract All", and run the .bat from the extracted folder.
echo.
pause
exit /b 1
