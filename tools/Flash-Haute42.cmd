@echo off
setlocal EnableExtensions
chcp 65001 >nul
title GP2040-CE Auto-Flash - Haute42 S16 (Haute42COSMOX)

set "FLASH_SCRIPT="
if exist "%~dp0auto-flash.ps1" set "FLASH_SCRIPT=%~dp0auto-flash.ps1"
if not defined FLASH_SCRIPT if exist "%~dp0tools\auto-flash.ps1" set "FLASH_SCRIPT=%~dp0tools\auto-flash.ps1"
if not defined FLASH_SCRIPT if exist "%~dp0toolsauto-flash.ps1" set "FLASH_SCRIPT=%~dp0toolsauto-flash.ps1"
if not defined FLASH_SCRIPT if exist "%~dp0tools\toolsauto-flash.ps1" set "FLASH_SCRIPT=%~dp0tools\toolsauto-flash.ps1"

if not defined FLASH_SCRIPT (
    echo [FEHLER] auto-flash.ps1 wurde nicht gefunden.
    echo Erwartet unter: "%~dp0auto-flash.ps1" oder "%~dp0tools\auto-flash.ps1"
    echo.
    pause
    exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%FLASH_SCRIPT%" -BoardFilter "Haute42COSMOX" -AutoBootsel %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
pause
exit /b %EXIT_CODE%
