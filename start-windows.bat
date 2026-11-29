@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 server.py & goto done)
where python >nul 2>nul && (python server.py & goto done)
echo Python 3.10 or newer was not found. Install it from python.org, tick "Add python.exe to PATH", then run this file again.
:done
pause
