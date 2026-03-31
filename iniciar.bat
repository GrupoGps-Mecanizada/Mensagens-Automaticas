@echo off
title GPS - Mensagens Automaticas

echo.
echo ========================================
echo   GPS - Mensagens Automaticas
echo ========================================
echo.

cd /d "%~dp0"

echo [1/5] Verificando Docker...
docker info >nul 2>&1
if errorlevel 1 (
    echo.
    echo ERRO: Docker Desktop nao esta rodando!
    echo Abra o Docker Desktop e aguarde iniciar, depois execute este arquivo novamente.
    echo.
    pause
    exit /b 1
)
echo Docker OK!

echo.
echo [2/5] Parando containers antigos...
docker-compose down >nul 2>&1

echo.
echo [3/5] Subindo os servicos (aguarde, pode demorar alguns minutos)...
docker-compose up -d --build
if errorlevel 1 (
    echo.
    echo ERRO ao subir os servicos. Verifique as mensagens acima.
    pause
    exit /b 1
)

echo.
echo [4/5] Aguardando Evolution API iniciar...
timeout /t 15 /nobreak >nul

echo.
echo [5/5] Configurando webhook do GPS Responde...
curl -s -X POST http://localhost:8080/webhook/set/meu-robo -H "apikey: gps-responde-2024" -H "Content-Type: application/json" -d "{\"url\": \"http://gps-responde:8502/webhook\", \"webhook_by_events\": false, \"webhook_base64\": false, \"events\": [\"MESSAGES_UPSERT\"]}" >nul 2>&1
echo Webhook configurado!

echo.
echo Abrindo painel no navegador...
timeout /t 3 /nobreak >nul
start "" "http://localhost:8501"

echo.
echo ========================================
echo   TUDO PRONTO!
echo ========================================
echo.
echo   Painel Principal:    http://localhost:8501
echo   Evolution Manager:   http://localhost:8081
echo.
echo   Para ativar o bot, envie pelo WhatsApp:
echo   "gps responde"
echo.
echo Para parar tudo, execute: parar.bat
echo.
pause
