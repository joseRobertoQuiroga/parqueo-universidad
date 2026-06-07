@echo off
title SmartPark Launcher
cd /d "%~dp0"

set VENV="%~dp0backend\venv\Scripts\python.exe"
set BACKEND_DIR="%~dp0backend"
set FRONTEND_DIR="%~dp0frontend"
set AGENT_DIR="%~dp0raspberry_agent"

echo ============================================
echo  SmartPark — Inicio Automatico
echo ============================================
echo.

REM ---- 1. Verificar Python ----
if not exist %VENV% (
    echo [ERROR] No se encuentra venv en backend\venv\
    echo Ejecuta: python -m venv backend\venv
    pause
    exit /b 1
)
echo [1/5] Python venv OK

REM ---- 2. Instalar dependencias Python ----
echo [2/5] Instalando dependencias Python...
%VENV% -m pip install keyboard -q
%VENV% -m pip install -r "%~dp0backend\requirements.txt" -q
if %errorlevel% neq 0 (
    echo [ADVERTENCIA] Error al instalar dependencias, continuando...
)
echo [2/5] Dependencias OK

REM ---- 3. Inicializar BD + datos de prueba ----
echo [3/5] Inicializando base de datos...
echo     Creando tablas y datos de prueba...
start "SmartPark Seed" /min cmd /c %VENV% "%~dp0backend\seed.py"
timeout /t 2 /nobreak >nul
echo [3/5] Base de datos OK

REM ---- 4. Verificar Node modules del frontend ----
echo [4/5] Verificando frontend...
if not exist "%~dp0frontend\node_modules" (
    echo     Instalando npm dependencies...
    cd /d %FRONTEND_DIR%
    call npm install
    cd /d "%~dp0"
)
echo [4/5] Frontend OK

REM ---- 5. Iniciar servicios ----
echo [5/5] Iniciando servicios...
echo.

start "SmartPark Backend" cmd /c "title Backend :8000 && cd /d %BACKEND_DIR% && %VENV% -m app.main"
timeout /t 4 /nobreak >nul

start "SmartPark Frontend" cmd /c "title Frontend :5173 && cd /d %FRONTEND_DIR% && npm run dev"
timeout /t 2 /nobreak >nul

start "SmartPark Agent" cmd /c "title Agent COM3/4/5 && cd /d %AGENT_DIR% && %VENV% direct_agent.py"

echo.
echo ============================================
echo  TODOS LOS SERVICIOS INICIADOS
echo ============================================
echo.
echo  Backend:  http://localhost:8000
echo  Frontend: http://localhost:5173
echo.
echo  Puertos seriales:
echo    COM3  -> Arduino Entrada (servo + led + ultrasonido)
echo    COM4  -> Arduino Salida  (RFID + servo + led)
echo    COM5  -> Arduino Parqueo (6 sensores + 6 LEDs)
echo.
echo  RFID USB: JT308 (teclea UID + Enter)
echo  Camara:   Indice 0 (Laptop integrada 640x480)
echo.
echo ============================================
echo  Cierra cada ventana para detener el servicio
echo ============================================
echo.
pause
