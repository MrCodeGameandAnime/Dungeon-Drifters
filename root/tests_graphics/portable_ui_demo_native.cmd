@echo off
if not exist "%~dp0profile" mkdir "%~dp0profile"
if errorlevel 1 exit /b 1
"%~dp0DungeonDrifters.exe" --data "%~dp0data" --profile-dir "%~dp0profile"
