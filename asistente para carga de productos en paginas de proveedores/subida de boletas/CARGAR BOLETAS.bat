@echo off
chcp 65001 >nul
setlocal
title Cargar boletas - Buena Vida
cd /d "%~dp0"

set "ASISTENTE=%~dp0.."
set "URL_LOCAL=http://127.0.0.1:8765/"
set "URL_RED=https://desktop-pci48ed.tail327208.ts.net:8765/boletas"

echo.
echo   CARGAR BOLETAS - BUENA VIDA
echo   ===========================
echo.

echo   [1/3] Prendiendo el asistente...
curl -s --max-time 3 "%URL_LOCAL%api/health" >nul 2>nul
if %errorlevel% == 0 (
  echo         ya estaba prendido.
  goto :prendido
)
call "%ASISTENTE%\abrir_asistente.bat"
echo         esperando a que levante...
for /l %%i in (1,1,20) do (
  curl -s --max-time 2 "%URL_LOCAL%api/health" >nul 2>nul
  if not errorlevel 1 goto :prendido
  timeout /t 1 >nul
)
echo         NO LEVANTO. Abrir a mano "abrir_asistente.bat" y mirar que dice.
pause
exit /b 1
:prendido

echo   [2/3] Mirando que este publicado en la red de Tailscale...
if exist "C:\Program Files\Tailscale\tailscale.exe" (
  "C:\Program Files\Tailscale\tailscale.exe" serve status | find "8765" >nul 2>nul
  if errorlevel 1 (
    echo         NO esta publicado. Para que Tati entre de afuera, correr:
    echo             tailscale serve --bg --https=8765 8765
  ) else (
    echo         publicado, Tati puede entrar.
  )
) else (
  echo         Tailscale no esta instalado. Tati no va a poder entrar de afuera.
)

echo   [3/3] Abriendo la sesion para mandar las fotos...
echo.
echo   ---------------------------------------------------------------
echo   Tati entra desde su computadora a:
echo   %URL_RED%
echo.
echo   Aca abajo escribi:  vamos a cargar boletas
echo   y despues manda las fotos de los papeles.
echo   ---------------------------------------------------------------
echo.

start "" "%URL_LOCAL%boletas"
claude
