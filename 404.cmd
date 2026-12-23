@echo off
setlocal
set "DD404_CALLER_DIR=%CD%"
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if errorlevel 1 goto try_python
set "DD404_PY=py -3"
goto launch

:try_python
where python >nul 2>nul
if errorlevel 1 goto missing
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if errorlevel 1 goto missing
set "DD404_PY=python"

:launch
pushd "%~dp0root"
if errorlevel 1 exit /b 1
%DD404_PY% -m tools.cli404 %*
set "DD404_EXIT=%errorlevel%"
popd
exit /b %DD404_EXIT%

:missing
echo 404 requires Python 3.10 or newer on PATH. 1>&2
exit /b 1
