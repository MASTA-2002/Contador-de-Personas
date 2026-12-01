"""Diagnóstico de la conexión MySQL del Contador de Personas.

Ejecuta:  python probar_mysql.py

Lee las credenciales de config.json (o de las variables CONTADOR_DB_*),
intenta conectar y explica qué pasa. Si conecta, crea/verifica la base de
datos y las tablas (sin modificar las existentes) y muestra un resumen.
No inserta datos de prueba.
"""

import sys

from config import ErrorConfig, cargar_config


def main():
    try:
        cfg_total = cargar_config(crear_si_falta=False)
    except ErrorConfig as e:
        print(e)
        return 2
    cfg = cfg_total["base_datos"]
    print("Probando conexión MySQL con estos datos:")
    print(f"  host={cfg['host']}  puerto={cfg['puerto']}  "
          f"usuario={cfg['usuario']}  bd={cfg['nombre_bd']}")
    print(f"  password={'(vacía)' if not cfg['password'] else '(definida, oculta)'}\n")

    try:
        import mysql.connector as mc
    except ImportError:
        print("Falta el conector. Instala:  pip install mysql-connector-python")
        return 1

    from database import BaseDatos, conectar_mysql

    try:
        con = conectar_mysql(cfg, crear_bd=True)
    except mc.Error as e:
        print(f"[ERROR] NO conecta: {e}\n")
        if e.errno == 1045:
            print("=> Usuario o contraseña incorrectos. Revisa base_datos.usuario y")
            print("   base_datos.password en config.json, o define CONTADOR_DB_PASSWORD.")
        elif e.errno == 2003:
            print("=> No hay servidor MySQL escuchando en ese host/puerto.")
            print("   Windows: inicia el servicio (p.ej. MySQL80) en services.msc.")
            print("   Linux:   sudo systemctl start mysql   (o mariadb)")
            print("   macOS:   brew services start mysql")
        elif e.errno == 1044:
            print("=> El usuario no tiene permiso para crear/usar esa base de datos.")
        return 1

    try:
        cur = con.cursor()
        try:
            cur.execute("SELECT VERSION()")
            print("[OK] Conexión correcta. Versión del servidor:", cur.fetchone()[0])
        finally:
            cur.close()
    finally:
        con.close()

    # Crear/verificar tablas usando la misma capa del proyecto.
    with BaseDatos(cfg_total, iniciar_sesion=False) as bd:
        if bd.backend != "mysql":
            print("[AVISO] La app cayó a SQLite pese a que la prueba conectó; revisa config.")
            return 1
        print("   Tablas 'personas', 'registro_conteo' y 'entidad' verificadas en "
              f"`{cfg['nombre_bd']}`.")
        print("   Resumen actual:", bd.resumen())
    print("\n[LISTO] El proyecto guardará en tu MySQL.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
