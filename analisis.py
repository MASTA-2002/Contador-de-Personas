"""Análisis de atributos de la persona (género y edad) con DeepFace.

Se ejecuta solo sobre el recorte de la persona y, opcionalmente, solo cuando
el cuerpo está completo en el frame (ver ``cuerpo_completo``), porque ahí la
estimación es más estable y barata de justificar.

DeepFace se importa de forma perezosa: así los tests y módulos puros no
necesitan tener TensorFlow cargado.
"""

import logging

log = logging.getLogger("analisis")

_DEEPFACE = None
_DEEPFACE_ERROR = None


def obtener_deepface():
    """Importa DeepFace una sola vez. Devuelve el módulo o None si no está usable.

    Si la importación falla (p.ej. TensorFlow >= 2.16 sin ``tf-keras``) se
    registra UN error explicativo y no se reintenta en cada frame.
    """
    global _DEEPFACE, _DEEPFACE_ERROR
    if _DEEPFACE is not None:
        return _DEEPFACE
    if _DEEPFACE_ERROR is not None:
        return None
    try:
        from deepface import DeepFace
        _DEEPFACE = DeepFace
        return _DEEPFACE
    except Exception as e:  # noqa: BLE001 - ImportError, ValueError de keras, etc.
        _DEEPFACE_ERROR = e
        log.error(
            "DeepFace no está disponible (%s: %s). Género, edad y rostro para "
            "re-identificación quedan desactivados. Revisa la instalación: "
            "pip install -r requirements.txt (incluye tf-keras).",
            type(e).__name__, e)
        return None


def deepface_disponible():
    return obtener_deepface() is not None


def _deepface():
    df = obtener_deepface()
    if df is None:
        raise RuntimeError("DeepFace no disponible") from _DEEPFACE_ERROR
    return df


def cuerpo_completo(x1, y1, x2, y2, ancho_frame, alto_frame, margen=8):
    """Heurística: ¿la bbox contiene un cuerpo entero (no recortado)?

    Se considera cuerpo completo si la caja no toca los bordes del frame y su
    relación alto/ancho es la típica de una persona de pie (más alta que ancha).
    """
    toca_borde = (
        x1 <= margen
        or y1 <= margen
        or x2 >= ancho_frame - margen
        or y2 >= alto_frame - margen
    )
    alto = max(1, y2 - y1)
    ancho = max(1, x2 - x1)
    proporcion = alto / ancho
    cubre_suficiente = alto >= 0.35 * alto_frame
    return (not toca_borde) and proporcion >= 1.4 and cubre_suficiente


def analizar_atributos(imagen, con_genero=True, con_edad=True):
    """Devuelve dict {'genero': 'Hombre'|'Mujer'|'Desconocido', 'edad': int|None}.

    Nunca lanza excepción: ante cualquier error devuelve valores neutros.
    """
    resultado = {"genero": "Desconocido", "edad": None}
    if imagen is None or getattr(imagen, "size", 0) == 0:
        return resultado

    acciones = []
    if con_genero:
        acciones.append("gender")
    if con_edad:
        acciones.append("age")
    if not acciones:
        return resultado

    deepface = obtener_deepface()
    if deepface is None:
        return resultado

    try:
        analisis = deepface.analyze(
            imagen,
            actions=acciones,
            enforce_detection=False,
            silent=True,
        )
        datos = analisis[0] if isinstance(analisis, list) else analisis

        if con_genero:
            resultado["genero"] = _traducir_genero(datos.get("dominant_gender"))
        if con_edad and datos.get("age") is not None:
            resultado["edad"] = int(round(datos["age"]))
    except Exception as e:  # noqa: BLE001
        log.debug("No se pudo analizar el recorte: %s", e)

    return resultado


def _traducir_genero(valor):
    if valor == "Man":
        return "Hombre"
    if valor == "Woman":
        return "Mujer"
    return "Desconocido"


# Compatibilidad con el módulo gender.py original
def detectar_genero(imagen):
    return _traducir_genero_inverso(analizar_atributos(imagen, con_edad=False)["genero"])


def _traducir_genero_inverso(valor):
    """Mantiene la salida 'Man'/'Woman' que esperaba el main.py viejo."""
    if valor == "Hombre":
        return "Man"
    if valor == "Mujer":
        return "Woman"
    return "Desconocido"
