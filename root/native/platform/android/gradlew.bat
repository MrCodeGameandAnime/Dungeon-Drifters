@echo off
powershell.exe -NoProfile -File "%~dp0gradle-bootstrap.ps1" %*
exit /b %ERRORLEVEL%
