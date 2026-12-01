"""Capa de base de datos para el Contador de Personas.

Escribe en el esquema YA EXISTENTE del usuario (base `practica`):

* ``personas``        : una fila por persona re-identificada
                        (ID_Persona, Genero_Aproximado, Edad_Aproximada,
                         Color_Aproximado, Corte_Cabello, Altura_Aproximada).
* ``registro_conteo`` : conteo agregado por entidad y sesión
                        (Conteo_Hombres, Conteo_Mujeres, Conteo_Total[generado]).
* ``entidad``         : la ubicación/cámara a la que pertenece el conteo
                        (referenciada por registro_conteo via llave foránea).

Backend configurable (``base_datos.backend``):
* ``"mysql"``  -> MySQL 8 / MariaDB (mysql-connector-python).
* ``"sqlite"`` -> archivo local que ESPEJA el mismo esquema (respaldo/pruebas).

Si MySQL no está disponible al iniciar, cae automáticamente a SQLite para no
perder la captura (``self.backend`` indica el backend real en uso).

Notas de diseño:
* Todas las consultas con datos usan parámetros (``%s`` / ``?``). Solo se
  interpolan identificadores fijos del código (tablas/columnas) y el nombre de
  la BD, que ``config.validar_config`` restringe a ``[A-Za-z0-9_]``.
* Las tablas se crean con ``CREATE TABLE IF NOT EXISTS``: nunca se alteran,
  borran ni migran tablas o datos existentes.
* ``ID_Persona`` e ``ID_Registro`` no son AUTO_INCREMENT en el esquema del
  usuario, así que se asignan con MAX(id)+1. Es seguro con UNA instancia del
  programa escribiendo a la vez; con varias, podrían chocar (ver README).
"""

import logging
import os
import re
from contextlib import contextmanager
from datetime import datetime

from config import cargar_config

log = logging.getLogger("db")

_IDENTIFICADOR_SQL = re.compile(r"^[A-Za-z0-9_]{1,64}$")
# utf8mb4_unicode_ci existe en MySQL 5.7/8.x y MariaDB (0900_ai_ci solo en MySQL 8).
COLLATION_MYSQL = "utf8mb4_unicode_ci"


def conectar_mysql(cfg_bd, crear_bd=False):
    """Abre una conexión MySQL con timeout. Opcionalmente crea la base de datos."""
    import mysql.connector

    nombre_bd = str(cfg_bd.get("nombre_bd", "practica"))
    if not _IDENTIFICADOR_SQL.match(nombre_bd):
        raise ValueError(f"Nombre de base de datos inválido: {nombre_bd!r}")
    parametros = dict(
        host=cfg_bd.get("host", "127.0.0.1"),
        port=int(cfg_bd.get("puerto", 3306)),
        user=cfg_bd.get("usuario", "root"),
        password=cfg_bd.get("password", ""),
        connection_timeout=int(cfg_bd.get("timeout_conexion_seg", 5)),
    )
    if crear_bd:
        servidor = mysql.connector.connect(**parametros)
        try:
            cur = servidor.cursor()
            try:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{nombre_bd}` "
                    f"CHARACTER SET utf8mb4 COLLATE {COLLATION_MYSQL}"
                )
            finally:
                cur.close()
        finally:
            servidor.close()
    return mysql.connector.connect(database=nombre_bd, autocommit=False, **parametros)


def conectar_sqlite(cfg_bd):
    """Abre (o crea) el archivo SQLite configurado, creando su carpeta si falta."""
    import sqlite3

    archivo = cfg_bd.get("sqlite_archivo", "personas.db")
    carpeta = os.path.dirname(os.path.abspath(archivo))
    os.makedirs(carpeta, exist_ok=True)
    conn = sqlite3.connect(archivo, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class BaseDatos:
    def __init__(self, config=None, iniciar_sesion=True):
        cfg = config or cargar_config()
        self.cfg = cfg["base_datos"]
        self.backend = str(self.cfg.get("backend", "sqlite")).lower()
        self.id_entidad = int(self.cfg.get("id_entidad", 1))
        self.nombre_entidad = self.cfg.get("nombre_entidad", "Camara Contador")
        self.conn = None
        self._ph = "?"
        self.id_registro = None
        self._conectar()
        try:
            self._asegurar_esquema()
            self._asegurar_entidad()
            # Una "sesión" = una fila en registro_conteo donde se acumula el conteo.
            if iniciar_sesion:
                self.id_registro = self._iniciar_registro_conteo()
        except Exception:
            self.cerrar()
            raise

    # -- conexión -----------------------------------------------------------

    def _conectar(self):
        if self.backend == "mysql":
            try:
                self.conn = conectar_mysql(self.cfg, crear_bd=True)
                self._ph = "%s"
                log.info("Conectado a MySQL %s:%s/%s.", self.cfg.get("host"),
                         self.cfg.get("puerto"), self.cfg.get("nombre_bd"))
                return
            except ImportError:
                log.warning("Falta mysql-connector-python; uso SQLite local.")
            except Exception as e:  # noqa: BLE001 - cualquier fallo -> respaldo
                log.warning("No se pudo conectar a MySQL (%s). Uso SQLite local "
                            "como respaldo.", e)
            self.backend = "sqlite"
        self.conn = conectar_sqlite(self.cfg)
        self._ph = "?"
        log.info("Usando SQLite -> %s", self.cfg.get("sqlite_archivo", "personas.db"))

    @contextmanager
    def _cursor(self, commit=False):
        """Cursor que siempre se cierra; hace commit o rollback según el caso."""
        if self.conn is None:
            raise RuntimeError("La conexión a la base de datos está cerrada.")
        if self.backend == "mysql":
            # Recupera la conexión si el servidor la cerró (wait_timeout, reinicio).
            try:
                self.conn.ping(reconnect=True, attempts=2, delay=1)
            except Exception as e:  # noqa: BLE001
                log.error("MySQL no responde: %s", e)
                raise
        cur = self.conn.cursor()
        try:
            yield cur
            if commit:
                self.conn.commit()
        except Exception:
            try:
                self.conn.rollback()
            except Exception:  # noqa: BLE001
                pass
            raise
        finally:
            cur.close()

    # -- esquema ------------------------------------------------------------

    def _asegurar_esquema(self):
        """Crea las tablas si no existen (respetando el esquema del usuario).

        En MySQL normalmente ya existen y esto es un no-op; en una BD nueva o en
        SQLite las crea idénticas. No modifica tablas existentes.
        """
        es_mysql = self.backend == "mysql"
        entero = "INT" if es_mysql else "INTEGER"

        with self._cursor(commit=True) as cur:
            cur.execute(f"""
            CREATE TABLE IF NOT EXISTS entidad (
                ID_Entidad {entero} NOT NULL PRIMARY KEY,
                Nombre VARCHAR(150) NOT NULL,
                Descripcion VARCHAR(255),
                Contacto VARCHAR(150),
                ID_Tipo_Entidad INT
            )""")

            cur.execute(f"""
            CREATE TABLE IF NOT EXISTS personas (
                ID_Persona {entero} NOT NULL PRIMARY KEY,
                Genero_Aproximado VARCHAR(50),
                Edad_Aproximada INT,
                Color_Aproximado VARCHAR(100),
                Corte_Cabello VARCHAR(100),
                Altura_Aproximada DECIMAL(5,2)
            )""")

            if es_mysql:
                cur.execute("""
                CREATE TABLE IF NOT EXISTS registro_conteo (
                    ID_Registro INT NOT NULL PRIMARY KEY,
                    ID_Entidad INT NOT NULL,
                    Fecha DATE,
                    Hora TIME,
                    Conteo_Hombres INT DEFAULT 0,
                    Conteo_Mujeres INT DEFAULT 0,
                    Conteo_Total INT GENERATED ALWAYS AS
                        (Conteo_Hombres + Conteo_Mujeres) STORED,
                    KEY ID_Entidad (ID_Entidad),
                    CONSTRAINT registro_conteo_ibfk_1 FOREIGN KEY (ID_Entidad)
                        REFERENCES entidad (ID_Entidad)
                )""")
            else:
                cur.execute("""
                CREATE TABLE IF NOT EXISTS registro_conteo (
                    ID_Registro INTEGER NOT NULL PRIMARY KEY,
                    ID_Entidad INTEGER NOT NULL REFERENCES entidad (ID_Entidad),
                    Fecha TEXT,
                    Hora TEXT,
                    Conteo_Hombres INTEGER DEFAULT 0,
                    Conteo_Mujeres INTEGER DEFAULT 0
                )""")

    def _asegurar_entidad(self):
        """Garantiza que exista la entidad configurada (FK de registro_conteo)."""
        ph = self._ph
        with self._cursor(commit=True) as cur:
            cur.execute(f"SELECT COUNT(*) FROM entidad WHERE ID_Entidad={ph}",
                        (self.id_entidad,))
            if cur.fetchone()[0] == 0:
                cur.execute(
                    f"""INSERT INTO entidad (ID_Entidad, Nombre, Descripcion, ID_Tipo_Entidad)
                    VALUES ({ph},{ph},{ph},NULL)""",
                    (self.id_entidad, self.nombre_entidad,
                     "Creada por el contador de personas"),
                )
                log.info("Entidad %s ('%s') creada.", self.id_entidad, self.nombre_entidad)

    @staticmethod
    def _proximo_id(cur, tabla, columna):
        # tabla/columna son constantes del código, nunca datos del usuario.
        cur.execute(f"SELECT COALESCE(MAX({columna}),0)+1 FROM {tabla}")
        return int(cur.fetchone()[0])

    def _iniciar_registro_conteo(self):
        """Crea la fila de conteo de ESTA sesión y devuelve su ID_Registro."""
        ahora = datetime.now()
        ph = self._ph
        with self._cursor(commit=True) as cur:
            id_reg = self._proximo_id(cur, "registro_conteo", "ID_Registro")
            cur.execute(
                f"""INSERT INTO registro_conteo
                (ID_Registro, ID_Entidad, Fecha, Hora, Conteo_Hombres, Conteo_Mujeres)
                VALUES ({ph},{ph},{ph},{ph},0,0)""",
                (id_reg, self.id_entidad,
                 ahora.strftime("%Y-%m-%d"), ahora.strftime("%H:%M:%S")),
            )
        log.info("Sesión de conteo iniciada (ID_Registro=%s).", id_reg)
        return id_reg

    # -- operaciones --------------------------------------------------------

    def guardar_persona(self, genero=None, edad=None, color=None,
                        corte=None, altura=None):
        """Inserta una persona re-identificada. Devuelve su ID_Persona."""
        ph = self._ph
        with self._cursor(commit=True) as cur:
            id_persona = self._proximo_id(cur, "personas", "ID_Persona")
            cur.execute(
                f"""INSERT INTO personas
                (ID_Persona, Genero_Aproximado, Edad_Aproximada,
                 Color_Aproximado, Corte_Cabello, Altura_Aproximada)
                VALUES ({ph},{ph},{ph},{ph},{ph},{ph})""",
                (id_persona, _norm_genero(genero), _int_o_none(edad),
                 color, corte, _float_o_none(altura)),
            )
        return id_persona

    def actualizar_persona(self, id_persona, genero=None, edad=None,
                           color=None, corte=None, altura=None):
        """Refina los atributos de una persona ya registrada (no pisa con NULL)."""
        ph = self._ph
        with self._cursor(commit=True) as cur:
            cur.execute(
                f"""UPDATE personas SET
                    Genero_Aproximado = COALESCE({ph}, Genero_Aproximado),
                    Edad_Aproximada   = COALESCE({ph}, Edad_Aproximada),
                    Color_Aproximado  = COALESCE({ph}, Color_Aproximado),
                    Corte_Cabello     = COALESCE({ph}, Corte_Cabello),
                    Altura_Aproximada = COALESCE({ph}, Altura_Aproximada)
                WHERE ID_Persona = {ph}""",
                (_norm_genero(genero), _int_o_none(edad), color, corte,
                 _float_o_none(altura), id_persona),
            )

    def incrementar_conteo(self, genero):
        """Suma 1 al contador de hombres o mujeres de la sesión actual."""
        if self.id_registro is None:
            return
        if genero == "Hombre":
            col = "Conteo_Hombres"
        elif genero == "Mujer":
            col = "Conteo_Mujeres"
        else:
            return  # género desconocido: el esquema solo cuenta H/M
        ph = self._ph
        with self._cursor(commit=True) as cur:
            cur.execute(
                f"UPDATE registro_conteo SET {col} = {col} + 1 WHERE ID_Registro = {ph}",
                (self.id_registro,),
            )

    def resumen(self):
        """Conteos de la sesión actual + total de personas registradas."""
        ph = self._ph
        hombres = mujeres = 0
        with self._cursor() as cur:
            if self.id_registro is not None:
                cur.execute(
                    f"SELECT Conteo_Hombres, Conteo_Mujeres FROM registro_conteo "
                    f"WHERE ID_Registro={ph}", (self.id_registro,))
                fila = cur.fetchone() or (0, 0)
                hombres, mujeres = int(fila[0] or 0), int(fila[1] or 0)
            cur.execute("SELECT COUNT(*) FROM personas")
            personas = int(cur.fetchone()[0])
        return {
            "hombres": hombres,
            "mujeres": mujeres,
            "total": hombres + mujeres,
            "personas_unicas": personas,
        }

    def cerrar(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except Exception as e:  # noqa: BLE001
                log.debug("Error al cerrar la conexión: %s", e)
            finally:
                self.conn = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cerrar()
        return False


# -- utilidades --------------------------------------------------------------

def _norm_genero(g):
    if g in ("Hombre", "Mujer"):
        return g
    return g if g else None


def _int_o_none(v):
    try:
        return int(round(float(v))) if v is not None else None
    except (TypeError, ValueError):
        return None


def _float_o_none(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
