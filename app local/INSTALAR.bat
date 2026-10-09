@echo off
chcp 65001 >nul
title Buena Vida - instalar lo que necesita la app
cd /d "%~dp0"

echo.
echo   INSTALANDO LO QUE NECESITA LA APP DE PEDIDOS
echo   ============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
  echo   NO encuentro Python en esta computadora.
  echo   Bajalo de python.org, y al instalarlo TILDA "Add Python to PATH".
  echo.
  pause
  exit /b 1
)

python --version
echo.
echo   Instalando... (tarda unos minutos la primera vez)
echo.

python -m pip install --upgrade pip
python -m pip install pandas requests openpyxl xlrd gspread google-auth google-auth-oauthlib google-api-python-client

echo.
echo   Comprobando que quedo todo...
python -c "import tkinter, pandas, requests, openpyxl, xlrd, gspread; from google.oauth2.service_account import Credentials; from googleapiclient.discovery import build; print('   LISTO: no falta nada')"
if errorlevel 1 (
  echo.
  echo   Algo no se instalo bien. Mira el error de arriba.
  pause
  exit /b 1
)

echo.
if exist "glass-setting-490410-q4-e3bf92bb93bb.json" (
  echo   [OK]   Esta la llave de Google
) else (
  echo   [FALTA] glass-setting-490410-q4-e3bf92bb93bb.json
  echo           Copialo con un pendrive a esta misma carpeta.
)
if exist ".env" (
  echo   [OK]   Esta el archivo .env con el token de Dux
) else (
  echo   [FALTA] .env
  echo           Copialo con un pendrive a esta misma carpeta.
)

echo.
echo   Para abrir la app: doble click en ABRIR LA APP.bat
echo.
pause
