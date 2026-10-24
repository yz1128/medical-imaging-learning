@echo off
powershell.exe -NoProfile -File "%~dp0start-study.ps1"
if errorlevel 1 pause
