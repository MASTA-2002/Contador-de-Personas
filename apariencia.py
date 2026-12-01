"""Rasgos de apariencia legibles para la tabla `personas`.

* ``color_dominante`` -> nombre del color de la ropa (Color_Aproximado).
* ``corte_cabello``   -> estimación simple de largo de cabello (Corte_Cabello).

Geometría/colorimetría con cv2+numpy; cv2 se importa de forma perezosa.
"""

import numpy as np

# Rangos de tono (HSV de OpenCV, H en 0..179) -> nombre en español.
_RANGOS_HUE = [
    (0, 10, "Rojo"),
    (10, 20, "Naranja"),
    (20, 33, "Amarillo"),
    (33, 85, "Verde"),
    (85, 100, "Cian"),
    (100, 130, "Azul"),
    (130, 150, "Morado"),
    (150, 170, "Rosa"),
    (170, 180, "Rojo"),
]


def _nombre_color(h, s, v):
    """Clasifica un pixel HSV (OpenCV) en un nombre de color."""
    if v < 45:
        return "Negro"
    if s < 40:
        return "Blanco" if v > 200 else "Gris"
    for lo, hi, nombre in _RANGOS_HUE:
        if lo <= h < hi:
            return nombre
    return "Desconocido"


def color_dominante(imagen_bgr):
    """Color de ropa aproximado: toma la franja del torso y devuelve su color."""
    import cv2

    if imagen_bgr is None or imagen_bgr.size == 0:
        return None
    alto = imagen_bgr.shape[0]
    # Franja del torso (aprox. 30%-65% de la altura del recorte).
    torso = imagen_bgr[int(alto * 0.30):int(alto * 0.65), :]
    if torso.size == 0:
        torso = imagen_bgr
    hsv = cv2.cvtColor(torso, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    # Color representativo = mediana (robusta a fondo/ruido).
    h, s, v = np.median(hsv, axis=0)
    return _nombre_color(int(h), int(s), int(v))


def corte_cabello(imagen_bgr):
    """Estimación gruesa del largo de cabello a partir de la región de la cabeza.

    Heurística simple (no es un clasificador): mide cuánto baja la zona de
    cabello respecto al ancho de la cabeza. Devuelve 'Corto'/'Medio'/'Largo'
    o None si no se puede estimar con confianza.
    """
    import cv2

    if imagen_bgr is None or imagen_bgr.size == 0:
        return None
    alto, ancho = imagen_bgr.shape[:2]
    if alto < 60 or ancho < 30:
        return None
    # Región de la cabeza: 20% superior del cuerpo.
    cabeza = imagen_bgr[0:int(alto * 0.20), :]
    if cabeza.size == 0:
        return None
    hsv = cv2.cvtColor(cabeza, cv2.COLOR_BGR2HSV)
    # Píxeles oscuros/saturados = posible cabello (muy aproximado).
    mascara = ((hsv[:, :, 2] < 90) | (hsv[:, :, 1] > 90)).astype(np.uint8)
    proporcion = mascara.mean()
    if proporcion < 0.15:
        return None  # poca señal -> no arriesgar una etiqueta
    if proporcion < 0.35:
        return "Corto"
    if proporcion < 0.6:
        return "Medio"
    return "Largo"
