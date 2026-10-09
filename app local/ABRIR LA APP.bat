@echo off
chcp 65001 >nul
title Buena Vida - generador de pedidos
cd /d "%~dp0"
start "" python "app_buena_vida_v4_17.py"
