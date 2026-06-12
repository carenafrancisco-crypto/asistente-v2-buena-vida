@echo off
setlocal
cd /d "%~dp0"

set "PY_HOME=C:\Users\Usuario\AppData\Local\Programs\Python\Python313"
set "PYTHON_EXE=%PY_HOME%\python.exe"
set "ASSISTANT_URL=http://127.0.0.1:8765/"
set "STAMP=%date:~-4,4%%date:~-7,2%%date:~-10,2%_%time:~0,2%%time:~3,2%%time:~6,2%"
set "STAMP=%STAMP: =0%"
set "LOG_FILE=%~dp0logs\arranque_asistente_%STAMP%.log"

if not exist "%~dp0logs" mkdir "%~dp0logs"

curl -s --max-time 2 "%ASSISTANT_URL%api/health" >nul 2>nul
if %errorlevel% == 0 (
  start "" "%ASSISTANT_URL%"
  exit /b
)

echo === %date% %time% === > "%LOG_FILE%"
echo Iniciando asistente desde %cd% >> "%LOG_FILE%"
echo Python esperado: %PYTHON_EXE% >> "%LOG_FILE%"

if exist "%PYTHON_EXE%" (
  start "Asistente Buena Vida" cmd /k ""%PYTHON_EXE%" "app_local\server.py" --open 1>>"%LOG_FILE%" 2>>&1"
  exit /b
)

where py >nul 2>nul
if %errorlevel% == 0 (
  start "Asistente Buena Vida" cmd /k "py -3 "app_local\server.py" --open 1>>"%LOG_FILE%" 2>>&1"
  exit /b
)

where python >nul 2>nul
if %errorlevel% == 0 (
  start "Asistente Buena Vida" cmd /k "python "app_local\server.py" --open 1>>"%LOG_FILE%" 2>>&1"
  exit /b
)

echo No encuentro una instalacion usable de Python.
echo Revise estas rutas:
echo   %PYTHON_EXE%
pause
