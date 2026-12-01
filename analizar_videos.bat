@echo off
REM Abre un selector para elegir uno o varios videos y los analiza.
REM Tambien acepta rutas:  analizar_videos.bat video1.mp4 carpeta_con_videos
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if "%~1"=="" (
    "%PY%" main.py --elegir-video
) else (
    "%PY%" main.py --video %*
)
pause
