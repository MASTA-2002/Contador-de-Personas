"""Contador de Personas — programa principal.

Flujo por frame:
  1. Lee la cámara (USB/HTTP/RTSP con reconexión WiFi).
  2. Detecta y sigue personas con YOLOv8 + ByteTrack (precisión configurable).
  3. Re-identifica cada track (rostro + apariencia) para asignar un
     persona_global_id estable -> la misma persona no se cuenta dos veces.
  4. Si el cuerpo está completo, estima género, edad y altura aproximada.
  5. Cuenta cruces de la línea y los guarda en MySQL (o SQLite de respaldo).

Configuración: editar ``config.json`` (se crea a partir de
``config.example.json`` la primera vez). Salir: tecla ESC o Ctrl+C.

Uso:
    python main.py                          # cámara de config.json
    python main.py --video a.mp4 b.avi      # uno o varios videos
    python main.py --video carpeta/         # todos los videos de una carpeta
    python main.py --video                  # todos los videos de ./videos
    python main.py --elegir-video           # ventana para escoger videos
Opciones: [--config RUTA] [--sin-ventana] [--log-nivel DEBUG|INFO|WARNING|ERROR]

Cada video se procesa como una sesión de conteo propia (una fila nueva en
``registro_conteo``). ESC detiene el video actual y los siguientes.
"""

import argparse
import copy
import logging
import os
import sys
import time

import cv2

from config import (DIR_PROYECTO, ErrorConfig, cargar_config, config_para_mostrar,
                    configurar_logging, validar_config)
from camara import EXTENSIONES_VIDEO, FuenteVideo, buscar_videos
from database import BaseDatos
from conteo import ContadorLineas
from reid import GaleriaReID, extraer_rasgos
from analisis import analizar_atributos, cuerpo_completo
from altura import estimar_altura
from apariencia import color_dominante, corte_cabello

log = logging.getLogger("main")

CARPETA_VIDEOS = os.path.join(DIR_PROYECTO, "videos")


def _argumentos(argv=None):
    ap = argparse.ArgumentParser(description="Contador de personas por visión artificial.")
    ap.add_argument("--config", help="ruta de config.json (por defecto, el del proyecto)")
    ap.add_argument("--sin-ventana", action="store_true",
                    help="no abrir ventana (servidores o equipos sin pantalla)")
    fuente = ap.add_mutually_exclusive_group()
    fuente.add_argument("--video", nargs="*", metavar="RUTA",
                        help="procesar videos en lugar de la cámara: archivos y/o "
                             "carpetas; sin rutas usa la carpeta ./videos")
    fuente.add_argument("--elegir-video", action="store_true",
                        help="abrir una ventana para escoger uno o varios videos")
    ap.add_argument("--log-nivel", choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                    help="nivel de registro (sobrescribe registro.nivel)")
    return ap.parse_args(argv)


def elegir_videos_con_dialogo():
    """Abre un selector de archivos (tkinter). Devuelve una lista de rutas."""
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        log.error("tkinter no está disponible en este Python; usa --video RUTA.")
        return []
    raiz = tk.Tk()
    raiz.withdraw()
    raiz.attributes("-topmost", True)
    patrones = " ".join(f"*{e}" for e in EXTENSIONES_VIDEO)
    rutas = filedialog.askopenfilenames(
        title="Elige uno o varios videos para analizar",
        initialdir=CARPETA_VIDEOS if os.path.isdir(CARPETA_VIDEOS) else DIR_PROYECTO,
        filetypes=[("Videos", patrones), ("Todos los archivos", "*.*")],
    )
    raiz.destroy()
    return list(rutas)


def _resolver_videos(args):
    """Lista de videos pedida por la línea de comandos, o None si es la cámara."""
    if args.elegir_video:
        rutas = elegir_videos_con_dialogo()
        if not rutas:
            log.info("No se eligió ningún video.")
            return []
    elif args.video is not None:
        rutas = args.video or [CARPETA_VIDEOS]
    else:
        return None
    videos, problemas = buscar_videos(rutas)
    for p in problemas:
        log.warning("%s", p)
    return videos


def main(argv=None):
    args = _argumentos(argv)
    configurar_logging(nivel=args.log_nivel or "INFO")
    try:
        cfg = cargar_config(args.config)
    except ErrorConfig as e:
        log.error("%s", e)
        return 2
    configurar_logging(cfg["registro"], nivel=args.log_nivel)
    if args.sin_ventana:
        cfg["interfaz"]["mostrar_ventana"] = False
    log.debug("Configuración efectiva: %s", config_para_mostrar(cfg))

    videos = _resolver_videos(args)
    try:
        if videos is None:
            return ejecutar(cfg)
        if not videos:
            log.error("No hay videos para analizar. Pon archivos (%s) en %s o "
                      "indica rutas con --video.", ", ".join(EXTENSIONES_VIDEO),
                      CARPETA_VIDEOS)
            return 1
        return procesar_videos(cfg, videos)
    except KeyboardInterrupt:
        log.info("Interrumpido por el usuario (Ctrl+C).")
        return 0


def procesar_videos(cfg, videos):
    """Analiza cada video como una sesión de conteo independiente."""
    resultados = []
    for n, ruta in enumerate(videos, 1):
        cfg_video = copy.deepcopy(cfg)
        cfg_video["camara"].update({"tipo": "archivo", "archivo": ruta})
        try:
            validar_config(cfg_video)
        except ErrorConfig as e:
            log.error("%s", e)
            return 2
        nombre = os.path.basename(ruta)
        log.info("=== Video %d/%d: %s ===", n, len(videos), nombre)
        info = {}
        codigo = ejecutar(cfg_video, titulo=f"{nombre} ({n}/{len(videos)})", resumen=info)
        resultados.append((nombre, codigo, info))
        if codigo != 0 and not info:
            log.error("No se pudo procesar %s; sigo con el siguiente.", nombre)
        if info.get("cancelado"):
            log.info("Análisis detenido con ESC; se omiten los videos restantes.")
            break

    log.info("===== Resumen de %d video(s) =====", len(resultados))
    for nombre, codigo, info in resultados:
        if info:
            log.info("%s: entradas=%d salidas=%d personas_unicas=%d%s", nombre,
                     info["entradas"], info["salidas"], info["personas_unicas"],
                     " (detenido)" if info.get("cancelado") else "")
        else:
            log.info("%s: ERROR (no se pudo abrir)", nombre)
    return 0 if all(c == 0 for _, c, _ in resultados) else 1


def ejecutar(cfg, titulo=None, resumen=None):
    """Bucle principal. Libera cámara, BD y ventanas aunque ocurra un error.

    Devuelve un código de salida (0 = correcto, 1 = error de cámara/modelo).
    Si se pasa ``resumen`` (dict), se rellena con entradas, salidas,
    personas_unicas y cancelado (True si se pulsó ESC).
    """
    from ultralytics import YOLO

    cfg_cam = cfg["camara"]
    cfg_det = cfg["deteccion"]
    cfg_cnt = cfg["conteo"]
    cfg_an = cfg["analisis"]
    cfg_reid = cfg["reid"]
    cfg_alt = cfg["altura"]
    cfg_ui = cfg["interfaz"]

    log.info("Cargando modelo %s ...", cfg_det["modelo"])
    try:
        model = YOLO(cfg_det["modelo"])
    except Exception as e:  # noqa: BLE001
        log.error("No se pudo cargar el modelo YOLO '%s': %s", cfg_det["modelo"], e)
        return 1

    fuente = FuenteVideo(cfg_cam)
    if not fuente.abierto():
        log.error("No se pudo abrir %s. Revisa config.json -> camara.",
                  "el video" if cfg_cam.get("tipo") == "archivo" else "la cámara")
        fuente.liberar()
        return 1

    bd = None
    mostrar = bool(cfg_ui.get("mostrar_ventana", True))
    try:
        bd = BaseDatos(cfg)
        contador = ContadorLineas(
            orientacion=cfg_cnt["orientacion_linea"],
            margen=cfg_cnt["margen_error"],
            cooldown_seg=cfg_cnt["cooldown_reconteo_seg"],
        )
        galeria = GaleriaReID(
            umbral=cfg_reid["umbral_similitud"],
            ttl_seg=cfg_reid["ttl_seg"],
            max_galeria=cfg_reid["max_galeria"],
            peso_rostro=cfg_reid["peso_rostro"],
            peso_cuerpo=cfg_reid["peso_cuerpo"],
            umbral_solo_cuerpo=cfg_reid["umbral_solo_cuerpo"],
            margen_ambiguedad=cfg_reid["margen_ambiguedad"],
        ) if cfg_reid.get("habilitar", True) else None
        carpeta_recortes = (cfg_ui["carpeta_recortes"]
                            if cfg_ui.get("guardar_recortes") else None)
        if carpeta_recortes:
            os.makedirs(carpeta_recortes, exist_ok=True)

        # Cachés por track_id de la sesión (evitan recalcular cada frame).
        track_a_global = {}     # track_id -> ID_Persona
        atributos = {}          # track_id -> {"genero","edad"}
        alturas = {}            # track_id -> cm
        colores = {}            # track_id -> nombre de color de ropa
        hombres = mujeres = 0
        linea_lista = False
        cancelado = False
        nombre_ventana = "Contador de Personas" + (f" - {titulo}" if titulo else "")

        while True:
            ok, frame = fuente.leer()
            if not ok or frame is None:
                log.info("Sin más frames; finalizando.")
                break

            # Tiempo del video (archivos) o del reloj (cámaras): ver FuenteVideo.tiempo.
            t_frame = fuente.tiempo()
            alto_f, ancho_f = frame.shape[:2]
            if not linea_lista:
                contador.configurar_linea(ancho_f, alto_f, cfg_cnt["posicion_relativa"])
                linea_lista = True

            resultados = model.track(
                frame,
                persist=True,
                tracker=cfg_det.get("tracker", "bytetrack.yaml"),
                classes=cfg_det.get("clases", [0]),
                conf=cfg_det["confianza_min"],
                iou=cfg_det["iou"],
                imgsz=cfg_det["imgsz"],
                verbose=False,
            )

            _dibujar_linea(frame, contador)

            r = resultados[0]
            if r.boxes is not None and r.boxes.id is not None:
                cajas = r.boxes.xyxy.cpu().numpy()
                ids = r.boxes.id.cpu().numpy()
                tracks_visibles = {int(t) for t in ids}

                for caja, track_id in zip(cajas, ids):
                    x1, y1, x2, y2 = map(int, caja)
                    track_id = int(track_id)
                    recorte = frame[max(0, y1):y2, max(0, x1):x2]
                    completo = cuerpo_completo(x1, y1, x2, y2, ancho_f, alto_f)

                    try:
                        # --- Re-identificación: asignar/recuperar ID_Persona ---
                        if track_id not in track_a_global:
                            color = color_dominante(recorte)
                            corte = corte_cabello(recorte)
                            # Quien está en pantalla ahora mismo no puede ser
                            # esta persona: se excluye de la búsqueda.
                            en_pantalla = {track_a_global[t] for t in tracks_visibles
                                           if t in track_a_global}
                            id_persona, es_nueva = _resolver_identidad(
                                galeria, recorte, bd, color, corte, en_pantalla, t_frame)
                            track_a_global[track_id] = id_persona
                            colores[track_id] = color
                            if es_nueva and carpeta_recortes:
                                _guardar_recorte(carpeta_recortes, id_persona, recorte)

                        id_persona = track_a_global[track_id]

                        # --- Género/edad (una vez, solo con cuerpo completo) ---
                        if track_id not in atributos and (
                            completo or not cfg_an.get("solo_cuerpo_completo", True)
                        ):
                            attrs = analizar_atributos(
                                recorte,
                                con_genero=cfg_an.get("habilitar_genero", True),
                                con_edad=cfg_an.get("habilitar_edad", True),
                            )
                            atributos[track_id] = attrs
                            bd.actualizar_persona(id_persona, genero=attrs["genero"],
                                                  edad=attrs["edad"])

                        attrs = atributos.get(track_id,
                                              {"genero": "Desconocido", "edad": None})

                        # --- Altura aproximada (una vez, solo con cuerpo completo) ---
                        if (cfg_an.get("habilitar_altura", True)
                                and completo and track_id not in alturas):
                            alturas[track_id] = estimar_altura(
                                x1, y1, x2, y2, ancho_f, alto_f, cfg_alt)
                            if alturas[track_id] is not None:
                                bd.actualizar_persona(id_persona,
                                                      altura=alturas[track_id])
                        altura_cm = alturas.get(track_id)

                        # --- Conteo por cruce de línea (clave = ID_Persona) ---
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                        evento = contador.actualizar(id_persona, cx, cy, t_frame)
                        if evento == "Entrada":
                            # registro_conteo solo cuenta por género (su esquema).
                            if attrs["genero"] == "Hombre":
                                hombres += 1
                            elif attrs["genero"] == "Mujer":
                                mujeres += 1
                            bd.incrementar_conteo(attrs["genero"])
                        if evento:
                            log.info("%s -> ID_Persona=%s (%s)", evento, id_persona,
                                     attrs["genero"])
                    except Exception as e:  # noqa: BLE001
                        # Un fallo puntual de BD no debe detener la captura.
                        log.error("Error procesando track %s: %s", track_id, e)
                        continue

                    _dibujar_persona(frame, x1, y1, x2, y2, id_persona, attrs,
                                     altura_cm, colores.get(track_id))

            _dibujar_panel(frame, contador, hombres, mujeres,
                           len(galeria) if galeria else 0)

            if mostrar:
                try:
                    cv2.imshow(nombre_ventana, frame)
                    if cv2.waitKey(1) & 0xFF == 27:  # ESC
                        cancelado = True
                        break
                except cv2.error as e:
                    # p.ej. Linux sin servidor gráfico u OpenCV "headless".
                    log.warning("No se puede mostrar la ventana (%s). Continúo sin "
                                "ventana; detén con Ctrl+C.", e)
                    mostrar = False

        unicas = len(galeria) if galeria else len(track_a_global)
        log.info("Resumen: entradas=%d salidas=%d aforo=%d personas_unicas=%d",
                 contador.entradas, contador.salidas, contador.aforo, unicas)
        if resumen is not None:
            resumen.update(entradas=contador.entradas, salidas=contador.salidas,
                           personas_unicas=unicas, cancelado=cancelado)
        return 0
    finally:
        fuente.liberar()
        if bd is not None:
            bd.cerrar()
        try:
            cv2.destroyAllWindows()
        except cv2.error:
            pass


def _resolver_identidad(galeria, recorte, bd, color, corte, en_pantalla=(), t=None):
    """Devuelve ``(ID_Persona, es_nueva)`` reutilizando identidades previas.

    ``en_pantalla``: ID_Persona visibles en este frame; no pueden coincidir.
    ``t``: instante del frame (tiempo del video o del reloj).
    Si la persona es nueva, crea su fila en `personas` (con color/corte ya
    disponibles); el género/edad/altura se refinan luego con actualizar_persona.
    """
    if galeria is None or recorte is None or recorte.size == 0:
        # Sin ReID: cada track es una persona nueva.
        return bd.guardar_persona(color=color, corte=corte), True

    rostro, cuerpo = extraer_rasgos(recorte, con_rostro=True)
    gid_local, es_nuevo = galeria.emparejar_o_crear(rostro, cuerpo, t=t, excluir=en_pantalla)
    if not es_nuevo:
        return gid_local, False
    # Identidad nueva -> fila en `personas`; alineamos el id de la galería con
    # el ID_Persona que asigna la base de datos.
    try:
        id_bd = bd.guardar_persona(color=color, corte=corte)
        return galeria.reasignar_id(gid_local, id_bd), True
    except Exception:
        # Sin fila en BD, la identidad local no debe quedar en la galería.
        galeria.eliminar(gid_local)
        raise


def _guardar_recorte(carpeta, id_persona, recorte):
    """Guarda la imagen de una persona nueva (opción interfaz.guardar_recortes)."""
    if recorte is None or recorte.size == 0:
        return
    ruta = os.path.join(carpeta, f"persona_{id_persona}_{int(time.time())}.jpg")
    if not cv2.imwrite(ruta, recorte):
        log.warning("No se pudo guardar el recorte en %s", ruta)


# --------------------------- dibujo de overlays ----------------------------

def _dibujar_linea(frame, contador):
    alto, ancho = frame.shape[:2]
    m = contador.margen
    color = (0, 255, 255)
    if contador.orientacion == "vertical":
        x = contador.linea
        cv2.line(frame, (x, 0), (x, alto), color, 2)
        cv2.line(frame, (x - m, 0), (x - m, alto), color, 1)
        cv2.line(frame, (x + m, 0), (x + m, alto), color, 1)
    else:
        y = contador.linea
        cv2.line(frame, (0, y), (ancho, y), color, 2)
        cv2.line(frame, (0, y - m), (ancho, y - m), color, 1)
        cv2.line(frame, (0, y + m), (ancho, y + m), color, 1)


def _dibujar_persona(frame, x1, y1, x2, y2, gid, attrs, altura_cm, color=None):
    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
    etiqueta = f"P{gid} - {attrs['genero']}"
    if attrs.get("edad") is not None:
        etiqueta += f" ~{attrs['edad']}a"
    if altura_cm:
        etiqueta += f" {altura_cm:.0f}cm"
    if color:
        etiqueta += f" [{color}]"
    cv2.putText(frame, etiqueta, (x1, max(15, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)


def _dibujar_panel(frame, contador, hombres, mujeres, unicas):
    lineas = [
        (f"Entradas: {contador.entradas}", (0, 255, 0)),
        (f"Salidas: {contador.salidas}", (0, 0, 255)),
        (f"Aforo: {contador.aforo}", (0, 255, 255)),
        (f"Hombres: {hombres}", (255, 0, 0)),
        (f"Mujeres: {mujeres}", (255, 0, 255)),
        (f"Personas unicas: {unicas}", (200, 200, 200)),
    ]
    y = 35
    for texto, color in lineas:
        cv2.putText(frame, texto, (20, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        y += 35


if __name__ == "__main__":
    sys.exit(main())
