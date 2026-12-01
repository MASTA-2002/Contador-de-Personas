@echo off
REM Inicia el Contador de Personas usando el entorno virtual local (.venv).
REM Argumentos opcionales se pasan a main.py, p.ej.:  iniciar.bat --sin-ventana
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py %*
) else (
    echo [AVISO] No existe .venv. Ejecuta setup.bat primero. Se intentara con el Python del sistema.
    python main.py %*
)
pause
