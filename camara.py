"""Fuente de video con reconexión, pensada para cámaras USB y WiFi.

Soporta cuatro tipos (config ``camara.tipo``):

* ``"usb"``     -> webcam local por índice (``camara.fuente``).
* ``"http"``    -> stream MJPEG/HTTP de una app de celular como *IP Webcam* o
                   *DroidCam*. Ejemplo de URL: ``http://192.168.1.50:8080/video``.
* ``"rtsp"``    -> cámara IP real. Ejemplo:
                   ``rtsp://usuario:clave@192.168.1.50:554/stream1``.
* ``"archivo"`` -> archivo de video local (pruebas reproducibles sin cámara).

Backends USB por sistema (``camara.backend = "auto"``):

* Windows -> DirectShow (``CAP_DSHOW``), luego Media Foundation (``CAP_MSMF``).
* macOS   -> AVFoundation (``CAP_AVFOUNDATION``).
* Linux   -> Video4Linux2 (``CAP_V4L2``).

Siempre se prueba ``CAP_ANY`` (autodetección de OpenCV) como último recurso.
Las cámaras WiFi pierden frames y se desconectan; ``FuenteVideo`` reintenta
abrir el stream automáticamente sin tumbar el programa.
"""

import logging
import os
import platform
import time

from config import ocultar_credenciales

log = logging.getLogger("camara")

EXTENSIONES_VIDEO = (".mp4", ".avi", ".mov", ".mkv", ".wmv", ".m4v", ".webm", ".mpg", ".mpeg")


def buscar_videos(rutas):
    """Expande archivos y carpetas a una lista ordenada de videos.

    Cada ruta puede ser un archivo de video o una carpeta (se toman los videos
    que contiene, sin entrar en subcarpetas). Devuelve ``(videos, problemas)``:
    rutas absolutas sin duplicados y mensajes sobre lo que se ignoró.
    """
    videos, problemas = [], []
    for ruta in rutas:
        ruta = os.path.abspath(ruta)
        if os.path.isdir(ruta):
            encontrados = sorted(
                os.path.join(ruta, n) for n in os.listdir(ruta)
                if n.lower().endswith(EXTENSIONES_VIDEO)
                and os.path.isfile(os.path.join(ruta, n)))
            if not encontrados:
                problemas.append(f"La carpeta no contiene videos: {ruta}")
            videos.extend(encontrados)
        elif os.path.isfile(ruta):
            if ruta.lower().endswith(EXTENSIONES_VIDEO):
                videos.append(ruta)
            else:
                problemas.append(f"No parece un video (extensión no admitida): {ruta}")
        else:
            problemas.append(f"No existe: {ruta}")
    vistos = set()
    unicos = [v for v in videos if not (os.path.normcase(v) in vistos
                                        or vistos.add(os.path.normcase(v)))]
    return unicos, problemas

_BACKENDS_AUTO = {
    "Windows": ["CAP_DSHOW", "CAP_MSMF"],
    "Darwin": ["CAP_AVFOUNDATION"],
    "Linux": ["CAP_V4L2"],
}
_BACKENDS_NOMBRE = {
    "dshow": "CAP_DSHOW",
    "msmf": "CAP_MSMF",
    "v4l2": "CAP_V4L2",
    "avfoundation": "CAP_AVFOUNDATION",
    "any": "CAP_ANY",
}
_AYUDA_PERMISOS = {
    "Darwin": ("En macOS concede acceso a la cámara a Terminal/VS Code/Python en "
               "Configuración del Sistema > Privacidad y seguridad > Cámara, y "
               "reinicia la terminal."),
    "Linux": ("En Linux comprueba que exista /dev/video* (v4l2-ctl --list-devices) "
              "y que tu usuario pertenezca al grupo 'video' (sudo usermod -aG "
              "video $USER y vuelve a iniciar sesión)."),
    "Windows": ("En Windows revisa Configuración > Privacidad y seguridad > Cámara "
                "(permitir acceso a apps de escritorio) y cierra otras apps que "
                "usen la cámara (Teams, Zoom, navegador). Si DirectShow falla, "
                "prueba camara.backend = \"msmf\"."),
}


def construir_origen(cfg_camara):
    """Traduce la config a lo que espera ``cv2.VideoCapture``."""
    tipo = (cfg_camara.get("tipo") or "usb").lower()
    if tipo == "usb":
        try:
            return int(cfg_camara.get("fuente", 0))
        except (TypeError, ValueError):
            raise ValueError("camara.fuente debe ser un índice entero (0, 1, ...).")
    if tipo == "archivo":
        archivo = cfg_camara.get("archivo", "")
        if not archivo:
            raise ValueError("camara.tipo='archivo' requiere 'archivo' en config.json.")
        return str(archivo)
    # http / rtsp -> URL de texto
    url = cfg_camara.get("url", "")
    if not url:
        raise ValueError(
            f"camara.tipo='{tipo}' requiere 'url' en config.json "
            "(ej. http://IP:8080/video o rtsp://user:pass@IP:554/stream)"
        )
    return url


def backends_usb(cv2, preferencia="auto", sistema=None):
    """Lista ordenada de constantes de backend a probar para una webcam USB."""
    sistema = sistema or platform.system()
    preferencia = (preferencia or "auto").lower()
    if preferencia == "auto":
        nombres = list(_BACKENDS_AUTO.get(sistema, []))
    else:
        nombres = [_BACKENDS_NOMBRE.get(preferencia, "CAP_ANY")]
    if "CAP_ANY" not in nombres:
        nombres.append("CAP_ANY")
    backends = []
    for nombre in nombres:
        valor = getattr(cv2, nombre, None)
        if valor is not None and valor not in backends:
            backends.append(valor)
    return backends


class FuenteVideo:
    def __init__(self, cfg_camara):
        self.cfg = cfg_camara
        self.tipo = (cfg_camara.get("tipo") or "usb").lower()
        self.origen = construir_origen(cfg_camara)
        self.indice_configurado = self.origen if self.tipo == "usb" else None
        # Un archivo de video que termina no debe "reconectarse" en bucle.
        self.reconectar = bool(cfg_camara.get("reconectar", True)) and self.tipo != "archivo"
        self.reintentos_max = int(cfg_camara.get("reintentos_max", 0))
        self.espera = float(cfg_camara.get("espera_reconexion_seg", 3.0))
        self.cap = None
        self._frames_leidos = 0
        self.fps_video = None
        self._abrir()

    @property
    def descripcion(self):
        """Origen apto para logs (sin contraseñas)."""
        if self.tipo == "usb":
            return f"webcam USB índice {self.origen}"
        return ocultar_credenciales(self.origen)

    def _abrir(self):
        import cv2

        if self.tipo == "usb":
            return self._abrir_usb(cv2)
        if self.tipo == "archivo":
            self.cap = cv2.VideoCapture(self.origen)
        else:
            self.cap = self._abrir_red(cv2)
        if self.cap is None or not self.cap.isOpened():
            log.error("No se pudo abrir %s.", self.descripcion)
            self.cap = None
            return False
        if self.tipo == "archivo":
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            if not fps or fps <= 0 or fps > 1000:
                log.warning("El video no indica sus FPS; se asumen 25 para medir el tiempo.")
                fps = 25.0
            self.fps_video = float(fps)
        self._fijar_resolucion(cv2)
        return True

    def _abrir_red(self, cv2):
        """HTTP/RTSP con FFMPEG y timeout de apertura/lectura si la versión lo admite."""
        timeout_ms = int(float(self.cfg.get("timeout_apertura_seg", 10.0)) * 1000)
        params = []
        if timeout_ms > 0:
            for prop in ("CAP_PROP_OPEN_TIMEOUT_MSEC", "CAP_PROP_READ_TIMEOUT_MSEC"):
                if hasattr(cv2, prop):
                    params += [getattr(cv2, prop), timeout_ms]
        if params and hasattr(cv2, "CAP_FFMPEG"):
            try:
                return cv2.VideoCapture(self.origen, cv2.CAP_FFMPEG, params)
            except (TypeError, cv2.error):
                pass  # OpenCV antiguo: firma sin parámetros
        return cv2.VideoCapture(self.origen)

    def _abrir_usb(self, cv2):
        """Abre una webcam local. Si el índice configurado no responde, escanea
        0..5 y usa el primero que entregue imagen."""
        backends = backends_usb(cv2, self.cfg.get("backend", "auto"))
        preferido = self.indice_configurado
        candidatos = [preferido] + [i for i in range(0, 6) if i != preferido]
        for idx in candidatos:
            for backend in backends:
                try:
                    cap = cv2.VideoCapture(idx, backend)
                except cv2.error as e:
                    log.debug("Backend %s falló en índice %s: %s", backend, idx, e)
                    continue
                if cap.isOpened():
                    ok, _ = cap.read()
                    if ok:
                        self.cap = cap
                        if idx != preferido:
                            log.warning("Índice %s no disponible; usando webcam en índice %s.",
                                        preferido, idx)
                        self.origen = idx
                        self._fijar_resolucion(cv2)
                        log.info("Webcam abierta (índice %s, backend %s).",
                                 idx, _nombre_backend(cv2, backend))
                        return True
                cap.release()

        self.cap = None
        log.error("No se encontró ninguna webcam USB (índices 0-5). %s",
                  _AYUDA_PERMISOS.get(platform.system(), ""))
        return False

    def _fijar_resolucion(self, cv2):
        ancho = int(self.cfg.get("ancho", 0) or 0)
        alto = int(self.cfg.get("alto", 0) or 0)
        fps = int(self.cfg.get("fps", 0) or 0)
        if self.cap is None or self.tipo == "archivo":
            return
        if ancho > 0 and alto > 0:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
        if fps > 0:
            self.cap.set(cv2.CAP_PROP_FPS, fps)

    def abierto(self):
        return self.cap is not None and self.cap.isOpened()

    def _reabrir(self):
        intentos = 0
        while True:
            intentos += 1
            log.warning("Reconectando a %s (intento %d)...", self.descripcion, intentos)
            self.liberar()
            if self._abrir():
                log.info("Cámara reconectada.")
                return True
            if self.reintentos_max and intentos >= self.reintentos_max:
                log.error("Se agotaron los %d reintentos de reconexión.", self.reintentos_max)
                return False
            time.sleep(self.espera)

    def leer(self):
        """Devuelve (ok, frame). Reintenta si la fuente WiFi/USB se cae."""
        if not self.abierto():
            if not self.reconectar or not self._reabrir():
                return False, None

        ok, frame = self.cap.read()
        if not ok:
            if self.tipo == "archivo":
                log.info("Fin del archivo de video.")
            elif self.reconectar and self._reabrir():
                ok, frame = self.cap.read()
        if ok and self.tipo == "archivo":
            self._frames_leidos += 1
        return ok, frame

    def tiempo(self):
        """Segundos del instante del último frame leído.

        En un archivo es el tiempo *dentro del video* (frames / FPS), así los
        tiempos de espera (cooldown, olvido de identidades) significan lo mismo
        aunque el video se procese más rápido o más lento que en tiempo real.
        En cámaras es la hora del reloj.
        """
        if self.tipo == "archivo" and self.fps_video:
            return self._frames_leidos / self.fps_video
        return time.time()

    def liberar(self):
        try:
            if self.cap is not None:
                self.cap.release()
        except Exception as e:  # noqa: BLE001 - liberar nunca debe fallar
            log.debug("Error al liberar la cámara: %s", e)
        finally:
            self.cap = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.liberar()
        return False


def _nombre_backend(cv2, valor):
    for nombre in ("CAP_DSHOW", "CAP_MSMF", "CAP_V4L2", "CAP_AVFOUNDATION", "CAP_ANY"):
        if getattr(cv2, nombre, None) == valor:
            return nombre
    return str(valor)
