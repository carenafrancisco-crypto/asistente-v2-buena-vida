@echo off
cd /d "%~dp0"
start "" http://127.0.0.1:8000/orders?mode=weekly
uvicorn app.main:app
pause
