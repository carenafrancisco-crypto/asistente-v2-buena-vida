@echo off
chcp 65001 >nul
title Buena Vida - armar los carritos
cd /d "%~dp0"

echo.
echo   ARMANDO LOS CARRITOS
echo   ====================
echo.
echo   Esto arma los cuatro carritos solo. No compra nada.
echo   Cuando termine, los deja abiertos para que los mires.
echo.

REM Los dos Chrome tienen que estar abiertos. Si no lo estan, los abre.
curl -s -m 3 http://127.0.0.1:9222/json/version >nul 2>&1
if errorlevel 1 (
  echo   Abriendo los navegadores...
  call "abrir-chrome-pedidos.bat"
  timeout /t 12 /nobreak >nul
)

node armar.js %1

echo.
echo   Terminado. Mira los carritos y comprá vos.
echo.
pause
