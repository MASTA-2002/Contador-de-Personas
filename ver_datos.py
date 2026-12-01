"""Visor rápido de los datos registrados (MySQL o SQLite, según config.json).

Uso:
    python ver_datos.py            # backend configurado
    python ver_datos.py --sqlite   # fuerza el archivo SQLite de respaldo

Solo lee: no crea tablas ni modifica datos.
"""

import argparse
import sys

from config import ErrorConfig, cargar_config
from database import conectar_mysql, conectar_sqlite

TABLAS = ("personas", "registro_conteo", "entidad")  # constantes, no entrada del usuario


def _conexion(cfg_bd, forzar_sqlite=False):
    if not forzar_sqlite and cfg_bd.get("backend") == "mysql":
        return conectar_mysql(cfg_bd), "MySQL"
    return conectar_sqlite(cfg_bd), f"SQLite ({cfg_bd['sqlite_archivo']})"


def _imprimir_tabla(conn, tabla):
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT * FROM {tabla}")
        cols = [d[0] for d in cur.description]
        filas = cur.fetchall()
    finally:
        cur.close()
    print(" | ".join(cols))
    for fila in filas:
        print(" | ".join("" if c is None else str(c) for c in fila))
    print(f"({len(filas)} filas)")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sqlite", action="store_true", help="leer el respaldo SQLite")
    args = ap.parse_args(argv)

    try:
        cfg_bd = cargar_config(crear_si_falta=False)["base_datos"]
        conn, origen = _conexion(cfg_bd, args.sqlite)
    except ErrorConfig as e:
        print(e)
        return 2
    except Exception as e:  # noqa: BLE001
        print(f"No se pudo conectar a la base de datos: {e}")
        print("Sugerencia: ejecuta 'python probar_mysql.py' o usa '--sqlite'.")
        return 1

    print(f"Origen: {origen}")
    try:
        for tabla in TABLAS:
            print(f"\n===== {tabla.upper()} =====")
            try:
                _imprimir_tabla(conn, tabla)
            except Exception as e:  # noqa: BLE001
                print(f"(No se pudo leer {tabla}: {e})")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
