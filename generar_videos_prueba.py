"""Genera videos de prueba con personas reales para el contador.

Recorta las personas de las dos fotos de ejemplo que trae Ultralytics
(``bus.jpg`` y ``zidane.jpg``) y las desplaza sobre un fondo neutro cruzando
la línea de conteo horizontal (a media altura, la de ``config.json`` por
defecto). No descarga nada.

Uso:
    python generar_videos_prueba.py            # escribe en ./videos
    python generar_videos_prueba.py --salida D:/otra_carpeta

Resultado esperado con la configuración por defecto (línea horizontal a 0.5):
bajar = Entrada, subir = Salida. Son escenas artificiales (personas recortadas
que se deslizan), útiles para probar el conteo y la base de datos; no miden la
precisión en condiciones reales.
"""

import argparse
import os

import cv2
import numpy as np

from config import DIR_PROYECTO

ANCHO, ALTO, FPS = 960, 720, 25
ALTO_PERSONA = 330          # >= 35 % del alto: cuenta como cuerpo completo
Y_INICIO, Y_FIN = 140, 600  # centroide: de arriba a abajo cruzando y=360

# nombre -> (descripción, [(persona, x_centro, sentido, frame_inicio)])
# sentido: +1 baja (Entrada), -1 sube (Salida)
ESCENAS = {
    "prueba_1_una_entrada.mp4": (
        "1 persona baja: 1 entrada",
        [(0, 480, +1, 10)]),
    "prueba_2_entrada_y_salida.mp4": (
        "1 persona baja y otra sube: 1 entrada, 1 salida",
        [(1, 300, +1, 10), (2, 660, -1, 70)]),
    "prueba_3_grupo.mp4": (
        "4 personas: 3 entradas, 1 salida",
        [(0, 170, +1, 10), (1, 400, +1, 40), (2, 620, -1, 25), (3, 820, +1, 70)]),
}


def _recortar_personas():
    """Recortes (BGR) de cada persona de las fotos de ejemplo, de mayor a menor."""
    import ultralytics
    from ultralytics import YOLO

    carpeta = os.path.join(os.path.dirname(ultralytics.__file__), "assets")
    modelo = YOLO(os.path.join(DIR_PROYECTO, "yolov8n.pt"))
    recortes = []
    for nombre in ("zidane.jpg", "bus.jpg"):
        img = cv2.imread(os.path.join(carpeta, nombre))
        if img is None:
            raise SystemExit(f"No se encontró la imagen de ejemplo {nombre} en {carpeta}")
        r = modelo(img, classes=[0], conf=0.5, verbose=False)[0]
        for x1, y1, x2, y2 in r.boxes.xyxy.cpu().numpy().astype(int):
            h, w = img.shape[:2]
            pad = 6
            x1, y1 = max(0, x1 - pad), max(0, y1 - pad)
            x2, y2 = min(w, x2 + pad), min(h, y2 + pad)
            # Solo personas casi enteras (más altas que anchas).
            if (y2 - y1) > 1.3 * (x2 - x1):
                recortes.append(img[y1:y2, x1:x2].copy())
    recortes.sort(key=lambda c: -c.shape[0])
    if len(recortes) < 4:
        raise SystemExit(f"Solo se encontraron {len(recortes)} personas; se necesitan 4.")
    return [_escalar(c) for c in recortes]


def _escalar(recorte):
    f = ALTO_PERSONA / recorte.shape[0]
    return cv2.resize(recorte, (max(1, int(recorte.shape[1] * f)), ALTO_PERSONA))


def _fondo():
    """Suelo gris con textura suave (sin nada que parezca una persona)."""
    rng = np.random.default_rng(7)
    base = np.linspace(150, 110, ALTO, dtype=np.float32)[:, None, None]
    fondo = np.repeat(np.repeat(base, ANCHO, axis=1), 3, axis=2)
    fondo += rng.normal(0, 6, fondo.shape).astype(np.float32)
    for x in range(0, ANCHO, 120):  # baldosas
        fondo[:, x:x + 2] -= 25
    for y in range(0, ALTO, 120):
        fondo[y:y + 2, :] -= 25
    return np.clip(fondo, 0, 255).astype(np.uint8)


def _pegar(frame, sprite, cx, cy):
    h, w = sprite.shape[:2]
    x1, y1 = int(cx - w / 2), int(cy - h / 2)
    fx1, fy1 = max(0, x1), max(0, y1)
    fx2, fy2 = min(ANCHO, x1 + w), min(ALTO, y1 + h)
    if fx1 >= fx2 or fy1 >= fy2:
        return
    frame[fy1:fy2, fx1:fx2] = sprite[fy1 - y1:fy2 - y1, fx1 - x1:fx2 - x1]


def generar(carpeta_salida):
    os.makedirs(carpeta_salida, exist_ok=True)
    personas = _recortar_personas()
    fondo = _fondo()
    pasos = 115  # ~4.6 s por cruce
    for nombre, (descripcion, actores) in ESCENAS.items():
        total = max(inicio for *_, inicio in actores) + pasos + 20
        ruta = os.path.join(carpeta_salida, nombre)
        out = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (ANCHO, ALTO))
        if not out.isOpened():
            raise SystemExit(f"OpenCV no puede escribir {ruta}")
        for f in range(total):
            frame = fondo.copy()
            for idx, x, sentido, inicio in actores:
                k = f - inicio
                if 0 <= k <= pasos:
                    avance = k / pasos
                    y = Y_INICIO + (Y_FIN - Y_INICIO) * (avance if sentido > 0 else 1 - avance)
                    _pegar(frame, personas[idx], x, y)
            out.write(frame)
        out.release()
        print(f"{nombre:34s} {total / FPS:4.1f} s  -> esperado: {descripcion}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--salida", default=os.path.join(DIR_PROYECTO, "videos"),
                    help="carpeta donde guardar los videos (por defecto ./videos)")
    generar(os.path.abspath(ap.parse_args().salida))


if __name__ == "__main__":
    main()
