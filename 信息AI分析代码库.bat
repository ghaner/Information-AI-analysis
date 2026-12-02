@echo off
chcp 65001 >nul
cd /d "%~dp0"
python src\pipeline.py --mode local
python src\report.py
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tool\open_report.ps1"
exit /b 0
