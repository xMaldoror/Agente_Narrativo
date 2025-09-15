@echo off
cd /d "%~dp0"
set PYTHONPATH=%CD%
python -X utf8 main.py
pause
