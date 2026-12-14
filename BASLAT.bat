@echo off
setlocal
cd /d "%~dp0"
title Doku - Yerel Veri Atolyesi
where python >nul 2>nul
if errorlevel 1 (
    py -3 -X utf8 doku.py --open
) else (
    python -X utf8 doku.py --open
)
if errorlevel 1 pause
