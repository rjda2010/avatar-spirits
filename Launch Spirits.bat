@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist "engine\game.py" if exist "world\simulation.py" goto unpacked
echo Niet alle bestanden zijn uitgepakt. Windows slaat bestanden over als het pad te lang is.
echo Pak de ZIP opnieuw uit in een korte map, bijvoorbeeld C:\Users\%USERNAME%\Games
pause
exit /b 1

:unpacked
if exist ".venv\Scripts\python.exe" goto dependencies
py -3.13 -m venv .venv && goto dependencies
py -3.12 -m venv .venv && goto dependencies
py -3.11 -m venv .venv && goto dependencies
python -m venv .venv && goto dependencies
echo Installeer Python 3.11, 3.12 of 3.13 met de Windows Python Launcher en probeer opnieuw.
pause
exit /b 1

:dependencies
if exist ".venv\avatar-ready" goto play
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
type nul > ".venv\avatar-ready"

:play
".venv\Scripts\python.exe" main.py
if errorlevel 1 goto failed
exit /b 0

:failed
echo Starten is mislukt. Bekijk de foutmelding hierboven.
pause
exit /b 1
