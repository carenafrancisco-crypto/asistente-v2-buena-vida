@echo off
chcp 65001 >nul
title Buena Vida - Hacer pedido
setlocal enabledelayedexpansion

set "AQUI=%~dp0"
set "MODULO=%AQUI%.."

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
echo   [1/3] Prendiendo el asistente...
curl -s -m 3 http://127.0.0.1:8765/api/health >nul 2>&1
if errorlevel 1 (
  if exist "%MODULO%\abrir_asistente.bat" (
    start "" /min cmd /c ""%MODULO%\abrir_asistente.bat""
    timeout /t 8 /nobreak >nul
  )
)
curl -s -m 3 http://127.0.0.1:8765/api/health >nul 2>&1
if errorlevel 1 (echo         no arranco solo, lo vemos juntos adentro) else (echo         listo)

REM ---------- 2. chrome ----------
echo   [2/3] Abriendo el navegador de %NOMBRE%...
curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (
  set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
  if not exist "!CHROME!" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
  if not exist "!CHROME!" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
  start "" "!CHROME!" --remote-debugging-port=%PUERTO% --user-data-dir="%LOCALAPPDATA%\BuenaVidaChromePedidos\%SUC%" --no-first-run --no-default-browser-check "about:blank"
  timeout /t 6 /nobreak >nul
)
curl -s -m 3 http://127.0.0.1:%PUERTO%/json/version >nul 2>&1
if errorlevel 1 (echo         no abrio, lo vemos juntos adentro) else (echo         listo)

REM ---------- 3. claude ----------
echo   [3/3] Llamando al asistente...
echo.
timeout /t 1 /nobreak >nul

cls
echo.
echo   ===============================================
echo      BUENA VIDA - PEDIDO PARA %NOMBRE%
echo   ===============================================
echo.
echo   OJO: todavia NO carga el carrito solo. Eso falta.
echo   Hoy lee el pedido, busca los productos en la web del
echo   proveedor, decide cual es cada uno y te dice que cargar.
echo   El click de agregar al carrito lo tenes que dar vos.
echo.
echo   Escribile como si le hablaras a una persona. Por ejemplo:
echo.
echo      revisa el pedido de pepino
echo      que productos no encontraste
echo      mostrame que quedo pendiente
echo.
echo   Cuando termines, cerra esta ventana.
echo.
echo   -----------------------------------------------
echo.

set "BV_SUCURSAL=%SUC%"
set "BV_SUCURSAL_NOMBRE=%NOMBRE%"
set "BV_PUERTO_CHROME=%PUERTO%"

cd /d "%AQUI%"
claude

echo.
echo   Listo. Podes cerrar esta ventana.
pause
