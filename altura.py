"""Estimación de la altura aproximada de una persona.

Dos métodos (configurables en ``config.json`` -> ``altura.metodo``):

1. ``"referencia"`` (simple y robusto)
   Proporción directa: si a una distancia de calibración una persona de
   ``altura_persona_referencia_cm`` ocupa ``bbox_alto_referencia_px`` píxeles,
   entonces ``altura ≈ alto_bbox_px / bbox_alto_referencia_px * altura_ref_cm``.
   Asume que la persona está cerca del plano de calibración. Es aproximado.

2. ``"triangulacion"`` (geométrico, modelo pinhole + plano de suelo)
   Conociendo el FOV (foco en px), la altura de montaje de la cámara y su
   inclinación, se calcula la distancia al sujeto a partir de la posición de
   sus pies en la imagen y, con ella, su altura real. Es una verdadera
   triangulación monocular sobre el plano del suelo.

Todas las funciones son geometría pura (solo usan ``math``), por lo que se
pueden probar sin cámara ni dependencias pesadas.
"""

import math


def foco_px_desde_fov(ancho_px, fov_horizontal_grados):
    """Distancia focal en píxeles a partir del FOV horizontal."""
    fov_rad = math.radians(fov_horizontal_grados)
    return (ancho_px / 2.0) / math.tan(fov_rad / 2.0)


def altura_por_referencia(alto_bbox_px, cfg):
    """Método de proporción simple. Devuelve cm (float) o None."""
    if alto_bbox_px <= 0:
        return None
    ref_px = float(cfg.get("bbox_alto_referencia_px", 400.0))
    ref_cm = float(cfg.get("altura_persona_referencia_cm", 170.0))
    if ref_px <= 0:
        return None
    return alto_bbox_px / ref_px * ref_cm


def distancia_al_suelo(v_pies, alto_frame, foco_px, altura_camara_cm,
                       inclinacion_grados):
    """Distancia horizontal (cm) de la cámara a los pies del sujeto.

    Modelo pinhole con la cámara a ``altura_camara_cm`` del suelo e inclinada
    ``inclinacion_grados`` hacia abajo. ``v_pies`` es la fila (px) del borde
    inferior de la bbox; ``cy`` se asume en el centro vertical del frame.
    """
    cy = alto_frame / 2.0
    # Ángulo del rayo a los pies respecto del eje óptico (positivo hacia abajo).
    alpha = math.atan2((v_pies - cy), foco_px)
    # Ángulo total bajo la horizontal.
    theta = math.radians(inclinacion_grados) + alpha
    if theta <= 1e-4:
        return None  # el rayo no corta el suelo por delante de la cámara
    return altura_camara_cm / math.tan(theta)


def altura_por_triangulacion(x1, y1, x2, y2, ancho_frame, alto_frame, cfg):
    """Altura real (cm) usando triangulación monocular. None si no es fiable."""
    alto_bbox = y2 - y1
    if alto_bbox <= 0:
        return None

    foco = foco_px_desde_fov(ancho_frame, float(cfg.get("fov_horizontal_grados", 70.0)))
    distancia = distancia_al_suelo(
        v_pies=y2,
        alto_frame=alto_frame,
        foco_px=foco,
        altura_camara_cm=float(cfg.get("altura_camara_cm", 250.0)),
        inclinacion_grados=float(cfg.get("inclinacion_camara_grados", 15.0)),
    )
    if distancia is None or distancia <= 0:
        return None

    # h_real = alto_bbox_px * distancia / foco  (proyección pinhole)
    return alto_bbox * distancia / foco


def estimar_altura(x1, y1, x2, y2, ancho_frame, alto_frame, cfg):
    """Punto de entrada: elige el método según la config y acota el resultado."""
    metodo = (cfg.get("metodo") or "referencia").lower()
    if metodo == "triangulacion":
        cm = altura_por_triangulacion(x1, y1, x2, y2, ancho_frame, alto_frame, cfg)
    else:
        cm = altura_por_referencia(y2 - y1, cfg)

    if cm is None:
        return None
    # Acota a un rango humano plausible para descartar valores absurdos.
    if cm < 80 or cm > 230:
        return None
    return round(cm, 1)
