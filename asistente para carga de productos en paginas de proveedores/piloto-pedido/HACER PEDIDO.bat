@echo off
chcp 65001 >nul
title Buena Vida - Hacer pedido
setlocal enabledelayedexpansion

set "AQUI=%~dp0"
set "MODULO=%AQUI%.."
set "PY=C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe"

cls
echo.
echo   ===============================================
echo      BUENA VIDA - ASISTENTE DE PEDIDOS
echo   ===============================================
echo.
echo   Para que sucursal es el pedido?
echo.
echo      1 - EL TREBOL
echo      2 - SAN JORGE
echo.
set /p "OP=   Escribi 1 o 2 y apreta Enter: "

if "%OP%"=="1" (
  set "SUC=el-trebol"
  set "NOMBRE=EL TREBOL"
  set "PUERTO=9222"
) else if "%OP%"=="2" (
  set "SUC=san-jorge"
  set "NOMBRE=SAN JORGE"
  set "PUERTO=9223"
) else (
  echo.
  echo   No entendi. Tenes que escribir 1 o 2.
  echo.
  pause
  exit /b 1
)

cls
echo.
echo   Preparando todo para %NOMBRE%. Esperame un momento...
echo.

REM ---------- 1. backend ----------
REM Sin --open a proposito: ese parametro abre el dashboard viejo en el navegador y
REM Tati no lo necesita para hacer un pedido. El backend si hace falta (ahi vive el
REM pedido, el catalogo y las equivalencias), pero puede trabajar sin pantalla.
echo   [1/3] Prendiendo el asistente...
curl -s -m 3 http://127.0.0.1:8765/api/health >nul 2>&1
if errorlevel 1 (
  if exist "%PY%" (
    start "Asistente Buena Vida" /min "%PY%" "%MODULO%\app_local\server.py"
  ) else (
    REM /d fija la carpeta de trabajo. Antes esto abria comillas adentro de comillas y no corria.
    start "Asistente Buena Vida" /min /d "%MODULO%" python app_local\server.py
  )
  timeout /t 9 /nobreak >nul
)
curl -s -m 3 http://127.0.0.1:8765/api/health >nul 2>&1
if errorlevel 1 (
  echo         no arranco solo. Avisale a Claude cuando entres.
) else (
  echo         listo
)

REM ---------- 2. chrome ----------
echo   [2/3] Abriendo el navegador de %NOMBRE%...
curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (
  set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
  if not exist "!CHROME!" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
  if not exist "!CHROME!" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
  start "" "!CHROME!" --remote-debugging-port=%PUERTO% --user-data-dir="%LOCALAPPDATA%\BuenaVidaChromePedidos\%SUC%" --no-first-run --no-default-browser-check "about:blank"
  timeout /t 7 /nobreak >nul
)
curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (
  echo         no abrio. Avisale a Claude cuando entres.
) else (
  echo         listo
  REM El recuadro del resumen del carrito. Chrome lo borra al cerrarse: se instala cada vez.
  node "%AQUI%cargar-extension.js" %PUERTO% >nul 2>&1
)

REM ---------- 3. claude ----------
echo   [3/3] Llamando al asistente...
timeout /t 1 /nobreak >nul

cls
echo.
echo   ===============================================
echo      PEDIDO PARA %NOMBRE%
echo   ===============================================
echo.
echo   Ahora te atiende el asistente. Escribile como a una persona.
echo.
echo   El te va a mostrar que pedidos hay y te va a ir guiando.
echo   Si algo no entiende, preguntale nomas.
echo.
echo   El NUNCA aprieta comprar. Arma el carrito y vos lo revisas.
echo.
echo   Cuando termines, cerra esta ventana.
echo.
echo   -----------------------------------------------
echo.

set "BV_SUCURSAL=%SUC%"
set "BV_SUCURSAL_NOMBRE=%NOMBRE%"
set "BV_PUERTO_CHROME=%PUERTO%"

cd /d "%AQUI%"

REM Se le pasa el primer mensaje ya escrito para que Claude salude y arranque solo.
REM Si entra sin nada, le queda a Tati la pantalla en blanco sin saber que escribir.
claude --permission-mode bypassPermissions "Hola. Soy Tati y quiero hacer un pedido para %NOMBRE%. Saludame corto, fijate que pedidos hay para esta sucursal en el escritorio, mostramelos con un numero cada uno y preguntame cual hago. No me pidas comandos ni rutas."

echo.
echo   Listo. Podes cerrar esta ventana.
pause
