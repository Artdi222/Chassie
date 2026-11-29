@echo off
rem Double-click to set up Chassie on Windows 10/11 (runs scripts\setup_windows.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_windows.ps1"
pause
