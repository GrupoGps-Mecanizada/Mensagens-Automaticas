@echo off
title GPS - Parar Servicos

echo.
echo ========================================
echo   Parando todos os servicos...
echo ========================================
echo.

cd /d "%~dp0"

docker-compose down

echo.
echo Todos os servicos foram parados.
echo.
pause
