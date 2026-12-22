@echo off
title VeloPath AI - GPU
cd /d "%~dp0"

:: Only finds Python and the virtual environment. The launcher detects the NVIDIA card and installs CUDA PyTorch.
set "PY_CMD="
where python >nul 2>nul
if %errorlevel% equ 0 set "PY_CMD=python"
if "%PY_CMD%"=="" (
    where py >nul 2>nul
    if %errorlevel% equ 0 set "PY_CMD=py"
)
if "%PY_CMD%"=="" if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Python was not found. Install Python 3.10 to 3.14 from https://www.python.org/downloads/
    echo         and tick "Add Python to PATH" during installation.
    pause
    exit /b 1
)

if not exist "venv\Scripts\activate.bat" (
    echo [*] Setting up virtual environment venv...
    %PY_CMD% -m venv venv
)
call venv\Scripts\activate.bat

python velopath\launcher.py --gpu %*
if errorlevel 1 (
    echo.
    echo [!] Server stopped with an error.
    pause
)
