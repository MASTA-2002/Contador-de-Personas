"""Simulador del Contador de Personas (sin cámara ni MySQL).

Inyecta "personas" sintéticas que cruzan la línea de conteo y las pasa por el
MISMO pipeline real (re-identificación -> conteo -> base de datos SQLite), para
poder ver/validar el comportamiento antes de emparejar la cámara WiFi.

Uso:
    python simular.py             # ventana con animación (requiere pantalla)
    python simular.py --headless  # sin ventana, imprime el resultado
"""

import argparse
import tempfile

import numpy as np

from config import cargar_config
from conteo import ContadorLineas
from reid import GaleriaReID
from database import BaseDatos


# Cada "persona" sintética: rasgo (vector de identidad), género, color BGR.
PERSONAS_SIM = [
    {"nombre": "A", "rasgo": [1, 0, 0, 0], "genero": "Hombre", "color": (0, 200, 0)},
    {"nombre": "B", "rasgo": [0, 1, 0, 0], "genero": "Mujer", "color": (200, 0, 0)},
]


def _guion(ancho, alto):
    """Genera (frame_idx, track_id, persona_idx, cx, cy) para la animación.

    Incluye a la persona A cruzando dos veces con dos track_id distintos
    (simula pérdida de seguimiento) para demostrar la re-identificación.
    """
    cx = ancho // 2
    eventos = []
    # Persona A entra con track 1 (de arriba abajo) frames 0..20
    for f in range(0, 21):
        eventos.append((f, 1, 0, cx - 100, int(alto * 0.2 + f * (alto * 0.6 / 20))))
    # Persona B entra con track 2, frames 5..25
    for f in range(5, 26):
        eventos.append((f, 2, 1, cx + 100, int(alto * 0.2 + (f - 5) * (alto * 0.6 / 20))))
    # Persona A reaparece con track 99 (mismo rasgo) y SALE frames 60..80
    for f in range(60, 81):
        eventos.append((f, 99, 0, cx - 100, int(alto * 0.8 - (f - 60) * (alto * 0.6 / 20))))
    return eventos


def resolver_identidad(galeria, bd, persona, track_a_global, track_id):
    if track_id in track_a_global:
        return track_a_global[track_id]
    rasgo = np.array(persona["rasgo"], dtype=np.float32)
    gid, nuevo = galeria.emparejar_o_crear(rostro=rasgo)
    if nuevo:
        gid = galeria.reasignar_id(
            gid, bd.guardar_persona(genero=persona["genero"], color="Verde"))
    track_a_global[track_id] = gid
    return gid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headless", action="store_true", help="sin ventana")
    args = ap.parse_args()

    ancho, alto = 1280, 720
    cfg = cargar_config(crear_si_falta=False)
    cfg["base_datos"]["backend"] = "sqlite"
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    cfg["base_datos"]["sqlite_archivo"] = tmp.name

    bd = BaseDatos(cfg)
    contador = ContadorLineas("horizontal", margen=40, cooldown_seg=2.0)
    contador.configurar_linea(ancho, alto, 0.5)
    galeria = GaleriaReID(umbral=0.6, ttl_seg=10000)
    track_a_global = {}

    guion = _guion(ancho, alto)
    n_frames = max(f for f, *_ in guion) + 1

    cv2 = None
    if not args.headless:
        try:
            import cv2 as _cv2
            cv2 = _cv2
        except Exception as e:  # noqa: BLE001
            print(f"[sim] Sin cv2 para ventana ({e}); paso a headless.")

    for frame_idx in range(n_frames):
        lienzo = None
        if cv2 is not None:
            lienzo = np.zeros((alto, ancho, 3), dtype=np.uint8)
            y = contador.linea
            cv2.line(lienzo, (0, y), (ancho, y), (0, 255, 255), 2)

        for f, track_id, p_idx, cx, cy in guion:
            if f != frame_idx:
                continue
            persona = PERSONAS_SIM[p_idx]
            gid = resolver_identidad(galeria, bd, persona,
                                    track_a_global, track_id)
            ev = contador.actualizar(gid, cx, cy, t=float(frame_idx))
            if ev:
                if ev == "Entrada":
                    bd.incrementar_conteo(persona["genero"])
                print(f"  frame {frame_idx:>3}: {ev} -> ID_Persona={gid} "
                      f"(track {track_id}, sim {persona['nombre']}, {persona['genero']})")
            if cv2 is not None:
                cv2.rectangle(lienzo, (cx - 40, cy - 80), (cx + 40, cy + 80),
                              persona["color"], 2)
                cv2.putText(lienzo, f"P{gid}", (cx - 40, cy - 90),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, persona["color"], 2)

        if cv2 is not None:
            cv2.putText(lienzo, f"Entradas:{contador.entradas} "
                                f"Salidas:{contador.salidas} "
                                f"Unicas:{len(galeria)}",
                        (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            cv2.imshow("Simulador - Contador de Personas", lienzo)
            if cv2.waitKey(60) == 27:
                break

    resumen = bd.resumen()
    print("\n=== RESULTADO DE LA SIMULACION ===")
    print(f"Movimientos -> Entradas: {contador.entradas}  Salidas: {contador.salidas}")
    print(f"registro_conteo -> Hombres: {resumen['hombres']}  "
          f"Mujeres: {resumen['mujeres']}  Total: {resumen['total']}")
    print(f"Personas registradas (re-identificadas): {resumen['personas_unicas']}")
    print("Esperado: 2 entradas / 1 salida, conteo Hombres=1 (entrada de A), "
          "Mujeres=1 (entrada de B), 2 personas (A se reconoce pese a otro track).")

    bd.cerrar()
    if cv2 is not None:
        cv2.destroyAllWindows()
    import os
    try:
        os.unlink(tmp.name)
    except OSError:
        pass


if __name__ == "__main__":
    main()
