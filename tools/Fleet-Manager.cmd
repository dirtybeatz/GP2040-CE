@echo off
setlocal EnableExtensions
chcp 65001 >nul
title GP2040-CE Fleet-Manager Bridge

set "PORT=8765"
if not "%~1"=="" set "PORT=%~1"

rem --- Pfad zur fleet-bridge.py suchen (Repo-Root oder tools/-Ordner) ---
set "BRIDGE_SCRIPT="
if exist "%~dp0tools\fleet-bridge.py" set "BRIDGE_SCRIPT=%~dp0tools\fleet-bridge.py"
if not defined BRIDGE_SCRIPT if exist "%~dp0fleet-bridge.py" set "BRIDGE_SCRIPT=%~dp0fleet-bridge.py"

if not defined BRIDGE_SCRIPT (
    echo [FEHLER] fleet-bridge.py wurde nicht gefunden.
    echo Erwartet unter: "%~dp0tools\fleet-bridge.py" oder "%~dp0fleet-bridge.py"
    echo.
    pause
    exit /b 1
)

rem --- Pruefen, ob die Bridge bereits auf dem Port laeuft ---
where curl.exe >nul 2>&1
if not errorlevel 1 (
    curl.exe -fsS --max-time 1 "http://127.0.0.1:%PORT%/bridge/status" >nul 2>&1
    if not errorlevel 1 (
        echo [INFO] Fleet-Bridge laeuft bereits auf Port %PORT% - oeffne Browser...
        start "" "http://127.0.0.1:%PORT%/fleet-manager.html"
        exit /b 0
    )
)

rem --- Verfuegbare Python-3-Installation ermitteln ---
set "PY_CMD="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3"

if not defined PY_CMD (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
    echo [FEHLER] Kein Python 3 gefunden.
    echo Installiere Python 3 z. B. per: winget install Python.Python.3.12
    echo.
    pause
    exit /b 1
)

echo ========================================================
echo   GP2040-CE Fleet-Manager Bridge (Port %PORT%)
echo   Dashboard: http://127.0.0.1:%PORT%/fleet-manager.html
echo   Beenden mit Strg+C oder Fenster schliessen.
echo ========================================================
echo.

%PY_CMD% "%BRIDGE_SCRIPT%" --port %PORT%
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [FEHLER] Bridge wurde mit Exit-Code %EXIT_CODE% beendet.
    pause
)

exit /b %EXIT_CODE%
