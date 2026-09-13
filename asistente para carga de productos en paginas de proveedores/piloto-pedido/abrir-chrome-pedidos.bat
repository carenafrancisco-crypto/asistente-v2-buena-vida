@echo off
REM Abre el Chrome dedicado a pedidos, con el canal de control prendido.
REM Es un Chrome aparte del de todos los dias: tiene su propia carpeta de perfil.
REM Chrome bloquea el canal de control sobre el perfil normal (proteccion anti robo de
REM cookies desde la version 136), por eso hace falta esta carpeta separada.

setlocal
set "PERFIL=%LOCALAPPDATA%\BuenaVidaChromePedidos"
set "PUERTO=9222"

set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" (
  echo No encontre Chrome instalado.
  pause
  exit /b 1
)

echo.
echo   Abriendo el Chrome de pedidos...
echo   Perfil: %PERFIL%
echo.

start "" "%CHROME%" --remote-debugging-port=%PUERTO% --user-data-dir="%PERFIL%" --no-first-run --no-default-browser-check "about:blank"

timeout /t 4 /nobreak >nul

curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (
  echo   [ATENCION] El canal de control no respondio en el puerto %PUERTO%.
  echo   Probable causa: quedo otro Chrome abierto con este mismo perfil.
  echo   Cerra ese Chrome y volve a correr este archivo.
) else (
  echo   Listo. Chrome de pedidos abierto y conectado.
)
echo.
pause
