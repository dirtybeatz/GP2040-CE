@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\auto-flash.ps1" -BoardFilter "Pico2W" -AutoBootsel
pause
