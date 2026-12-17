@echo off
TITLE SmartCosmos - Ambiente local
color 0D

if not exist ".env" (
    echo Falta o arquivo .env na raiz. Copie .env.example para .env e preencha SECRET_KEY e FIELD_ENCRYPTION_KEYS.
    echo Veja docs\AMBIENTE_LOCAL.md
    pause
    exit /b 1
)

echo ====================================================
echo   Subindo banco, Redis, API, workers e frontend...
echo ====================================================
docker compose up -d --build
if errorlevel 1 (
    echo Falhou. O Docker Desktop esta aberto?
    pause
    exit /b 1
)

echo.
docker compose ps
echo.
echo ====================================================
echo   Pronto:
echo     App:  http://localhost:3030
echo     API:  http://localhost:8030/docs
echo   Primeiro uso: crie seu administrador com
echo     docker compose exec backend python -m src.cli create-admin --email voce@exemplo.com --name "Seu Nome"
echo ====================================================
start http://localhost:3030
pause
