@echo off
REM Abre el Chrome dedicado a pedidos de una sucursal, con el canal de control prendido.
REM
REM Buena Vida es cliente de cada proveedor DOS veces: una por El Trebol y otra por San Jorge.
REM Un navegador no puede tener dos sesiones del mismo sitio a la vez, asi que cada sucursal
REM tiene su propia carpeta de perfil y su propio puerto.
REM
REM Uso:  abrir-chrome-pedidos.bat el-trebol
REM       abrir-chrome-pedidos.bat san-jorge
REM
REM Sin argumento, pregunta.
REM
REM Es un Chrome aparte del de todos los dias. Chrome bloquea el canal de control sobre el
REM perfil normal (proteccion anti robo de cookies, desde la version 136), por eso va separado.

setlocal enabledelayedexpansion
set "SUCURSAL=%~1"

if "%SUCURSAL%"=="" (
  echo.
  echo   Para que sucursal es el pedido?
  echo.
  echo     1^) El Trebol
  echo     2^) San Jorge
  echo.
  set /p "OPCION=  Escribi 1 o 2 y apreta Enter: "
  if "!OPCION!"=="1" set "SUCURSAL=el-trebol"
  if "!OPCION!"=="2" set "SUCURSAL=san-jorge"
)

if /i "%SUCURSAL%"=="el-trebol" (
  set "NOMBRE=Buena Vida EL TREBOL"
  set "PUERTO=9222"
) else if /i "%SUCURSAL%"=="san-jorge" (
  set "NOMBRE=Buena Vida SAN JORGE"
  set "PUERTO=9223"
) else (
  echo.
  echo   No reconoci la sucursal "%SUCURSAL%".
  echo   Tiene que ser  el-trebol  o  san-jorge
  echo.
  pause
  exit /b 1
)

set "PERFIL=%LOCALAPPDATA%\BuenaVidaChromePedidos\%SUCURSAL%"

set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" (
  echo No encontre Chrome instalado.
  pause
  exit /b 1
)

echo.
echo   Abriendo Chrome de pedidos - %NOMBRE%
echo   Perfil: %PERFIL%
echo.

start "" "%CHROME%" --remote-debugging-port=%PUERTO% --user-data-dir="%PERFIL%" --no-first-run --no-default-browser-check "about:blank"

timeout /t 5 /nobreak >nul

curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (
  echo   [ATENCION] El canal de control no respondio en el puerto %PUERTO%.
  echo   Probable causa: quedo otro Chrome abierto con el perfil de %NOMBRE%.
  echo   Cerra ese Chrome y volve a correr este archivo.
) else (
  echo   Listo. Chrome de %NOMBRE% abierto y conectado.
  REM El recuadro del resumen del carrito. Chrome lo borra al cerrarse: se instala cada vez.
  node "%~dp0cargar-extension.js" %PUERTO%
)
echo.
pause
