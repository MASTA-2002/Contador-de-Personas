@echo off
REM Prepara el entorno en Windows: crea .venv e instala dependencias.
cd /d "%~dp0"
echo ============================================
echo  Configuracion del entorno - Contador de Personas
echo ============================================

REM Preferir el lanzador "py" (instalador oficial); si no, "python".
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY (
    where python >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo [ERROR] Python no esta instalado o no esta en el PATH.
    echo Descargalo desde: https://www.python.org/downloads/  ^(3.10 - 3.12, 64 bits^)
    echo Marca "Add Python to PATH" durante la instalacion.
    pause
    exit /b 1
)

echo [1/4] Python encontrado:
%PY% --version

if exist ".venv\Scripts\python.exe" (
    echo [2/4] El entorno virtual .venv ya existe; se reutiliza.
) else (
    echo [2/4] Creando entorno virtual .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
)

echo [3/4] Actualizando pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip

echo [4/4] Instalando dependencias (puede tardar varios minutos)...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [ADVERTENCIA] Algunas dependencias fallaron. Revisa los errores de arriba.
    pause
    exit /b 1
)

if not exist "config.json" (
    copy /Y "config.example.json" "config.json" >nul
    echo Se creo config.json a partir de config.example.json. Editalo antes de iniciar.
)

echo.
echo ============================================
echo  Instalacion completada.
echo ============================================
echo Para ejecutar:  iniciar.bat    (o: .venv\Scripts\python.exe main.py)
pause
