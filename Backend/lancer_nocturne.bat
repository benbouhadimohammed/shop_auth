@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHON=C:\Python314\python.exe
if exist "..\venv\Scripts\python.exe" set PYTHON=..\venv\Scripts\python.exe
if exist "venv\Scripts\python.exe" set PYTHON=venv\Scripts\python.exe
"%PYTHON%" script_nocturne.py >> nocturne.log 2>&1