@echo off
setlocal

set "ROOT=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%preparar_texto_revision_ia.ps1"

echo.
echo No se copiaron .env ni credenciales.
pause
