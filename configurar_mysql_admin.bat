@echo off
REM ============================================================
REM  Configura MySQL (Windows) para el Contador de Personas.
REM  - Cambia la contrasena de root@localhost por la que ESCRIBAS
REM    (se pide de forma oculta; no queda guardada en este archivo).
REM  - Crea la base de datos: practica
REM  Usa el mecanismo --init-file de MySQL (no necesita la clave
REM  actual de root). REQUIERE ADMINISTRADOR: se auto-eleva (UAC).
REM
REM  ATENCION: detiene el servicio MySQL mientras se aplica el cambio.
REM  Rutas por defecto para MySQL Server 8.0; para otra version define
REM  antes MYSQL_BIN y MYSQL_INI, y MYSQL_SERVICIO si no es MySQL80.
REM  Evita en la contrasena los caracteres  ' " %% ^& ^| ^< ^> ^^
REM ============================================================

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Solicitando permisos de administrador...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

setlocal
if not defined MYSQL_BIN set "MYSQL_BIN=C:\Program Files\MySQL\MySQL Server 8.0\bin"
if not defined MYSQL_INI set "MYSQL_INI=C:\ProgramData\MySQL\MySQL Server 8.0\my.ini"
if not defined MYSQL_SERVICIO set "MYSQL_SERVICIO=MySQL80"
set "MYSQLD=%MYSQL_BIN%\mysqld.exe"
set "MYSQLADMIN=%MYSQL_BIN%\mysqladmin.exe"
set "INITSQL=%TEMP%\cdp_init_%RANDOM%.sql"

if not exist "%MYSQLD%" (
    echo [ERROR] No se encontro %MYSQLD%. Define MYSQL_BIN con la carpeta bin de MySQL.
    pause
    exit /b 1
)

echo.
set "NEWPASS="
for /f "usebackq delims=" %%p in (`powershell -NoProfile -Command "$s=Read-Host 'Nueva contrasena para root@localhost' -AsSecureString; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"`) do set "NEWPASS=%%p"
if not defined NEWPASS (
    echo [ERROR] La contrasena no puede estar vacia.
    pause
    exit /b 1
)

echo.
echo === 1/5  Generando instrucciones SQL temporales ===
> "%INITSQL%" echo ALTER USER 'root'@'localhost' IDENTIFIED BY '%NEWPASS%';
>> "%INITSQL%" echo CREATE DATABASE IF NOT EXISTS practica CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

echo.
echo === 2/5  Deteniendo el servicio %MYSQL_SERVICIO% ===
net stop %MYSQL_SERVICIO%
timeout /t 3 /nobreak >nul

echo.
echo === 3/5  Arrancando MySQL temporal con --init-file ===
start "mysqld-temp" /MIN "%MYSQLD%" --defaults-file="%MYSQL_INI%" --init-file="%INITSQL%"
echo Esperando a que se apliquen los cambios...
timeout /t 12 /nobreak >nul

echo.
echo === 4/5  Cerrando la instancia temporal ===
set "MYSQL_PWD=%NEWPASS%"
"%MYSQLADMIN%" -u root shutdown 2>nul
set "MYSQL_PWD="
timeout /t 5 /nobreak >nul
REM El servicio esta detenido: cualquier mysqld.exe vivo es la instancia temporal.
taskkill /F /IM mysqld.exe >nul 2>&1
timeout /t 2 /nobreak >nul
del "%INITSQL%" >nul 2>&1

echo.
echo === 5/5  Reiniciando el servicio %MYSQL_SERVICIO% ===
net start %MYSQL_SERVICIO%
set "NEWPASS="

echo.
echo ============================================================
echo  LISTO. root@localhost usa ahora la contrasena que escribiste.
echo  Base de datos 'practica' creada/verificada.
echo  Guarda la contrasena en la variable CONTADOR_DB_PASSWORD o en
echo  tu config.json local y ejecuta:  python probar_mysql.py
echo ============================================================
echo.
pause
