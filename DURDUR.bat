@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    py -3 -X utf8 doku.py --stop
) else (
    python -X utf8 doku.py --stop
)
if errorlevel 1 pause
