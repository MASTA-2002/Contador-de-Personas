"""Carga y validación de la configuración del Contador de Personas.

La configuración local vive en ``config.json`` (no se comparte: contiene
credenciales). ``config.example.json`` es la plantilla versionable.
Si falta ``config.json`` se crea a partir de la plantilla (o de los valores
por defecto de abajo) y las claves ausentes se completan con esos valores.

Variables de entorno que tienen prioridad sobre ``config.json`` (útiles para
no guardar secretos en disco):

* ``CONTADOR_CONFIG``        -> ruta alternativa del archivo de configuración.
* ``CONTADOR_DB_BACKEND``    -> "mysql" o "sqlite".
* ``CONTADOR_DB_HOST``, ``CONTADOR_DB_PUERTO``, ``CONTADOR_DB_USUARIO``,
  ``CONTADOR_DB_PASSWORD``, ``CONTADOR_DB_NOMBRE``.
* ``CONTADOR_CAMARA_URL``    -> URL HTTP/RTSP (puede llevar credenciales).

Las rutas relativas (``sqlite_archivo``, ``modelo``, ``carpeta_recortes``)
se resuelven respecto a la carpeta del proyecto, no al directorio actual,
para que el programa funcione igual desde cualquier terminal o sistema.
"""

import copy
import json
import logging
import os
import re
import shutil

log = logging.getLogger("config")

DIR_PROYECTO = os.path.dirname(os.path.abspath(__file__))
RUTA_CONFIG = os.path.join(DIR_PROYECTO, "config.json")
RUTA_EJEMPLO = os.path.join(DIR_PROYECTO, "config.example.json")

CONFIG_POR_DEFECTO = {
    "camara": {
        # tipo: "usb"     -> usa "fuente" (índice 0,1,...)
        #       "http"    -> stream MJPEG/HTTP de una app de celular (IP Webcam / DroidCam)
        #       "rtsp"    -> cámara IP real
        #       "archivo" -> archivo de video local (pruebas sin cámara)
        "tipo": "usb",
        "fuente": 0,
        "url": "",
        "archivo": "",
        # backend USB: "auto" | "dshow" | "msmf" | "v4l2" | "avfoundation" | "any"
        "backend": "auto",
        "ancho": 1280,
        "alto": 720,
        "fps": 0,
        "reconectar": True,
        "reintentos_max": 0,            # 0 = infinitos
        "espera_reconexion_seg": 3.0,
        "timeout_apertura_seg": 10.0,   # solo HTTP/RTSP
        "nombre": "camara_principal"
    },
    "base_datos": {
        "backend": "mysql",            # "mysql" o "sqlite"
        "host": "127.0.0.1",
        "puerto": 3306,
        "usuario": "root",
        "password": "",                # mejor: variable CONTADOR_DB_PASSWORD
        "nombre_bd": "practica",
        "timeout_conexion_seg": 5,
        "sqlite_archivo": "personas.db",
        "id_entidad": 1,
        "nombre_entidad": "Camara Contador"
    },
    "deteccion": {
        "modelo": "yolov8n.pt",        # yolov8s.pt / yolov8m.pt = más preciso (se descargan solos)
        "confianza_min": 0.45,
        "iou": 0.5,
        "imgsz": 640,
        "tracker": "bytetrack.yaml",
        "clases": [0]                  # 0 = persona
    },
    "conteo": {
        "orientacion_linea": "horizontal",  # "horizontal" o "vertical"
        "posicion_relativa": 0.5,           # 0..1 respecto al alto/ancho del frame
        "margen_error": 40,
        "cooldown_reconteo_seg": 5.0        # tiempo mínimo para volver a contar a la misma persona
    },
    "analisis": {
        "habilitar_genero": True,
        "habilitar_edad": True,
        "habilitar_altura": True,
        "solo_cuerpo_completo": True
    },
    "reid": {
        "habilitar": True,
        "umbral_similitud": 0.62,      # similitud mínima "misma persona" cuando hay rostro
        "umbral_solo_cuerpo": 0.90,    # más exigente si solo se compara la ropa (sin rostro)
        "margen_ambiguedad": 0.05,     # si dos candidatos empatan dentro de este margen -> nueva
        "max_galeria": 500,
        "ttl_seg": 1800,               # se olvida a una persona tras este tiempo sin verla
        "peso_rostro": 0.6,            # mezcla rostro vs apariencia corporal (0..1)
        "peso_cuerpo": 0.4
    },
    "altura": {
        "metodo": "referencia",        # "referencia" (simple) o "triangulacion" (geométrico)
        # --- método "referencia" (proporción simple) ---
        "altura_persona_referencia_cm": 170.0,
        "bbox_alto_referencia_px": 400.0,
        # --- método "triangulacion" (pinhole + plano de suelo) ---
        "fov_horizontal_grados": 70.0,
        "altura_camara_cm": 250.0,
        "inclinacion_camara_grados": 15.0
    },
    "interfaz": {
        "mostrar_ventana": True,
        "guardar_recortes": False,
        "carpeta_recortes": "recortes"
    },
    "registro": {
        "nivel": "INFO",               # DEBUG | INFO | WARNING | ERROR
        "archivo": ""                  # vacío = solo consola; p.ej. "contador.log"
    }
}

# Variables de entorno -> (sección, clave, conversor)
_ENV_OVERRIDES = {
    "CONTADOR_DB_BACKEND": ("base_datos", "backend", str),
    "CONTADOR_DB_HOST": ("base_datos", "host", str),
    "CONTADOR_DB_PUERTO": ("base_datos", "puerto", int),
    "CONTADOR_DB_USUARIO": ("base_datos", "usuario", str),
    "CONTADOR_DB_PASSWORD": ("base_datos", "password", str),
    "CONTADOR_DB_NOMBRE": ("base_datos", "nombre_bd", str),
    "CONTADOR_CAMARA_URL": ("camara", "url", str),
}

_IDENTIFICADOR_SQL = re.compile(r"^[A-Za-z0-9_]{1,64}$")


class ErrorConfig(ValueError):
    """La configuración tiene valores inválidos."""


def _fusionar(base, extra):
    """Mezcla recursiva: ``extra`` (usuario) pisa a ``base`` (defaults)."""
    resultado = copy.deepcopy(base)
    for clave, valor in (extra or {}).items():
        if (
            clave in resultado
            and isinstance(resultado[clave], dict)
            and isinstance(valor, dict)
        ):
            resultado[clave] = _fusionar(resultado[clave], valor)
        else:
            resultado[clave] = valor
    return resultado


def ruta_proyecto(ruta):
    """Convierte una ruta relativa en absoluta respecto a la carpeta del proyecto.

    Expande ``~`` y variables de entorno. Las rutas absolutas no cambian.
    """
    if not ruta:
        return ruta
    ruta = os.path.expandvars(os.path.expanduser(str(ruta)))
    if os.path.isabs(ruta):
        return os.path.normpath(ruta)
    return os.path.normpath(os.path.join(DIR_PROYECTO, ruta))


def _crear_config_local(ruta):
    """Crea ``config.json`` copiando la plantilla (o los valores por defecto)."""
    try:
        if os.path.exists(RUTA_EJEMPLO):
            shutil.copyfile(RUTA_EJEMPLO, ruta)
        else:
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(CONFIG_POR_DEFECTO, f, indent=2, ensure_ascii=False)
        log.info("Se creó %s. Edítalo con los datos de tu cámara y base de datos.", ruta)
    except OSError as e:
        log.warning("No se pudo crear %s (%s). Uso valores por defecto.", ruta, e)


def _aplicar_entorno(cfg):
    for var, (seccion, clave, conv) in _ENV_OVERRIDES.items():
        valor = os.environ.get(var)
        if valor is None or valor == "":
            continue
        try:
            cfg[seccion][clave] = conv(valor)
        except ValueError:
            raise ErrorConfig(f"La variable de entorno {var}={valor!r} no es válida.")
        log.debug("%s.%s tomado de la variable de entorno %s", seccion, clave, var)


def _num(cfg, seccion, clave, minimo=None, maximo=None, entero=False, errores=None):
    valor = cfg[seccion].get(clave)
    try:
        valor = int(valor) if entero else float(valor)
    except (TypeError, ValueError):
        errores.append(f"{seccion}.{clave} debe ser numérico (valor actual: {valor!r}).")
        return
    if minimo is not None and valor < minimo:
        errores.append(f"{seccion}.{clave} debe ser >= {minimo} (valor actual: {valor}).")
    elif maximo is not None and valor > maximo:
        errores.append(f"{seccion}.{clave} debe ser <= {maximo} (valor actual: {valor}).")
    else:
        cfg[seccion][clave] = valor


def _opcion(cfg, seccion, clave, opciones, errores):
    valor = str(cfg[seccion].get(clave, "")).strip().lower()
    if valor not in opciones:
        errores.append(
            f"{seccion}.{clave}={cfg[seccion].get(clave)!r} no es válido. "
            f"Opciones: {', '.join(sorted(opciones))}."
        )
    else:
        cfg[seccion][clave] = valor


def validar_config(cfg):
    """Valida y normaliza tipos. Lanza ``ErrorConfig`` con todos los problemas."""
    errores = []

    _opcion(cfg, "camara", "tipo", {"usb", "http", "rtsp", "archivo"}, errores)
    _opcion(cfg, "camara", "backend",
            {"auto", "any", "dshow", "msmf", "v4l2", "avfoundation"}, errores)
    tipo = cfg["camara"].get("tipo")
    if tipo == "usb":
        _num(cfg, "camara", "fuente", minimo=0, entero=True, errores=errores)
    elif tipo in ("http", "rtsp"):
        url = str(cfg["camara"].get("url") or "")
        if not url:
            errores.append(f"camara.tipo='{tipo}' requiere camara.url "
                           "(o la variable CONTADOR_CAMARA_URL).")
        elif not url.lower().startswith(("http://", "https://") if tipo == "http"
                                         else ("rtsp://", "rtsps://")):
            errores.append(f"camara.url no parece una URL {tipo.upper()}: "
                           f"{ocultar_credenciales(url)}")
    elif tipo == "archivo":
        archivo = cfg["camara"].get("archivo")
        if not archivo:
            errores.append("camara.tipo='archivo' requiere camara.archivo.")
        else:
            cfg["camara"]["archivo"] = ruta_proyecto(archivo)
            if not os.path.isfile(cfg["camara"]["archivo"]):
                errores.append(f"No existe el video {cfg['camara']['archivo']}.")
    for clave in ("ancho", "alto", "fps", "reintentos_max"):
        _num(cfg, "camara", clave, minimo=0, entero=True, errores=errores)
    _num(cfg, "camara", "espera_reconexion_seg", minimo=0, errores=errores)
    _num(cfg, "camara", "timeout_apertura_seg", minimo=0, errores=errores)

    _opcion(cfg, "base_datos", "backend", {"mysql", "sqlite"}, errores)
    _num(cfg, "base_datos", "puerto", minimo=1, maximo=65535, entero=True, errores=errores)
    _num(cfg, "base_datos", "id_entidad", minimo=1, entero=True, errores=errores)
    _num(cfg, "base_datos", "timeout_conexion_seg", minimo=1, entero=True, errores=errores)
    if not _IDENTIFICADOR_SQL.match(str(cfg["base_datos"].get("nombre_bd", ""))):
        errores.append("base_datos.nombre_bd solo admite letras, números y '_' (máx. 64).")
    cfg["base_datos"]["sqlite_archivo"] = ruta_proyecto(
        cfg["base_datos"].get("sqlite_archivo") or "personas.db")

    _num(cfg, "deteccion", "confianza_min", minimo=0, maximo=1, errores=errores)
    _num(cfg, "deteccion", "iou", minimo=0, maximo=1, errores=errores)
    _num(cfg, "deteccion", "imgsz", minimo=32, entero=True, errores=errores)
    modelo = str(cfg["deteccion"].get("modelo") or "")
    if not modelo:
        errores.append("deteccion.modelo no puede estar vacío.")
    elif os.path.exists(ruta_proyecto(modelo)):
        # Si el archivo existe junto al proyecto, usar ruta absoluta. Si no,
        # se deja el nombre tal cual para que Ultralytics lo descargue.
        cfg["deteccion"]["modelo"] = ruta_proyecto(modelo)

    _opcion(cfg, "conteo", "orientacion_linea", {"horizontal", "vertical"}, errores)
    _num(cfg, "conteo", "posicion_relativa", minimo=0, maximo=1, errores=errores)
    _num(cfg, "conteo", "margen_error", minimo=0, entero=True, errores=errores)
    _num(cfg, "conteo", "cooldown_reconteo_seg", minimo=0, errores=errores)

    _num(cfg, "reid", "umbral_similitud", minimo=-1, maximo=1, errores=errores)
    _num(cfg, "reid", "umbral_solo_cuerpo", minimo=-1, maximo=1, errores=errores)
    _num(cfg, "reid", "margen_ambiguedad", minimo=0, maximo=1, errores=errores)
    _num(cfg, "reid", "max_galeria", minimo=1, entero=True, errores=errores)
    _num(cfg, "reid", "ttl_seg", minimo=0, errores=errores)
    _num(cfg, "reid", "peso_rostro", minimo=0, errores=errores)
    _num(cfg, "reid", "peso_cuerpo", minimo=0, errores=errores)

    _opcion(cfg, "altura", "metodo", {"referencia", "triangulacion"}, errores)

    cfg["interfaz"]["carpeta_recortes"] = ruta_proyecto(
        cfg["interfaz"].get("carpeta_recortes") or "recortes")
    _opcion(cfg, "registro", "nivel", {"debug", "info", "warning", "error"}, errores)
    cfg["registro"]["nivel"] = cfg["registro"]["nivel"].upper() \
        if isinstance(cfg["registro"]["nivel"], str) else "INFO"
    if cfg["registro"].get("archivo"):
        cfg["registro"]["archivo"] = ruta_proyecto(cfg["registro"]["archivo"])

    if errores:
        raise ErrorConfig("Configuración inválida:\n  - " + "\n  - ".join(errores))
    return cfg


def cargar_config(ruta=None, crear_si_falta=True, validar=True):
    """Devuelve la configuración fusionada con los valores por defecto.

    Orden de prioridad: variables de entorno > archivo > valores por defecto.
    Si el archivo no existe y ``crear_si_falta`` es True, se crea a partir de
    ``config.example.json``. Un JSON mal formado es un error (no se ignora en
    silencio, para no conectarse con credenciales equivocadas).
    """
    ruta = ruta or os.environ.get("CONTADOR_CONFIG") or RUTA_CONFIG
    usuario = {}
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8-sig") as f:
                usuario = json.load(f)
        except json.JSONDecodeError as e:
            raise ErrorConfig(f"{ruta} no es un JSON válido (línea {e.lineno}, "
                              f"columna {e.colno}): {e.msg}") from e
        except OSError as e:
            raise ErrorConfig(f"No se pudo leer {ruta}: {e}") from e
        if not isinstance(usuario, dict):
            raise ErrorConfig(f"{ruta} debe contener un objeto JSON.")
    elif crear_si_falta:
        _crear_config_local(ruta)
        if os.path.exists(ruta):
            return cargar_config(ruta, crear_si_falta=False, validar=validar)

    cfg = _fusionar(CONFIG_POR_DEFECTO, usuario)
    _aplicar_entorno(cfg)
    if validar:
        validar_config(cfg)
    return cfg


def ocultar_credenciales(url):
    """``rtsp://user:clave@host`` -> ``rtsp://user:***@host`` (para logs)."""
    return re.sub(r"(//[^:/@]+):[^@/]*@", r"\1:***@", str(url))


def configurar_logging(cfg_registro=None, nivel=None):
    """Configura el logging de la aplicación (consola y archivo opcional)."""
    cfg_registro = cfg_registro or {}
    nivel = (nivel or cfg_registro.get("nivel") or "INFO").upper()
    manejadores = [logging.StreamHandler()]
    archivo = cfg_registro.get("archivo")
    if archivo:
        os.makedirs(os.path.dirname(archivo) or ".", exist_ok=True)
        manejadores.append(logging.FileHandler(archivo, encoding="utf-8"))
    logging.basicConfig(
        level=getattr(logging, nivel, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=manejadores,
        force=True,
    )


def config_para_mostrar(cfg):
    """Copia de la configuración sin secretos (para imprimir/depurar)."""
    seguro = copy.deepcopy(cfg)
    if seguro["base_datos"].get("password"):
        seguro["base_datos"]["password"] = "***"
    if seguro["camara"].get("url"):
        seguro["camara"]["url"] = ocultar_credenciales(seguro["camara"]["url"])
    return seguro


if __name__ == "__main__":
    import pprint
    configurar_logging()
    pprint.pprint(config_para_mostrar(cargar_config()))
