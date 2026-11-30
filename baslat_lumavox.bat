@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY312=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if exist "%PY312%" (
    "%PY312%" main.py %*
) else (
    py -3.12 main.py %*
)
