@echo off
rem GTA Hub - Installation per Doppelklick / double-click to install
rem Startet das Einrichtungsfenster (Lib\setup.ps1). Ohne Adminrechte; nur der Autostart fragt einmal nach.
powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0Lib\setup.ps1"
if errorlevel 1 (
  echo.
  echo Setup konnte nicht starten / Setup could not start.
  pause
)
