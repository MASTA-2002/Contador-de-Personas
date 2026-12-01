"""Re-identificación de personas ("triangulación" de identidad).

Objetivo: que la MISMA persona no se cuente como IDs distintos. Cuando el
tracker asigna un ``track_id`` nuevo (porque la persona salió y volvió, o el
seguimiento se cortó), comparamos sus rasgos contra una galería de identidades
ya vistas. Si la similitud supera el umbral, reutilizamos su ``persona_global_id``
y lo tratamos como "la misma persona que volvió a pasar".

La identidad se "triangula" en el espacio de características combinando dos
señales independientes:

* **Rostro**: vector de embedding facial (DeepFace), muy discriminativo.
* **Cuerpo**: histograma de color HSV de la ropa, útil cuando no hay rostro.

El comparador (``GaleriaReID``) es numpy puro y se puede probar sin cámara.
La extracción de rasgos (``extraer_rasgos``) usa cv2/DeepFace de forma perezosa.
"""

import time

import numpy as np


def _normalizar(v):
    v = np.asarray(v, dtype=np.float32).ravel()
    norma = np.linalg.norm(v)
    if norma < 1e-8:
        return None
    return v / norma


def similitud_coseno(a, b):
    """Similitud coseno en [-1, 1]. Devuelve None si algún vector es inválido."""
    na, nb = _normalizar(a), _normalizar(b)
    if na is None or nb is None or na.shape != nb.shape:
        return None
    return float(np.dot(na, nb))


class GaleriaReID:
    """Galería de identidades con coincidencia por similitud y olvido por TTL.

    Tres salvaguardas contra unir a personas distintas en una sola identidad:

    * ``excluir`` en :meth:`buscar`: las identidades visibles en el mismo frame
      no pueden ser la persona nueva (dos personas a la vez no son la misma).
    * ``umbral_solo_cuerpo``: si no hay rostro en la comparación, solo queda el
      color de la ropa, que es poco distintivo; se exige más similitud.
    * ``margen_ambiguedad``: si el mejor candidato apenas supera al segundo,
      la coincidencia es dudosa y se crea una identidad nueva.

    Medido en ``vtest.avi`` (OpenCV) con el histograma de ropa: con 0.62, el
    15.6 % de pares de personas distintas visibles a la vez superaban el
    umbral; con 0.90, el 0.8 %.
    """

    def __init__(self, umbral=0.62, ttl_seg=1800, max_galeria=500,
                 peso_rostro=0.6, peso_cuerpo=0.4, umbral_solo_cuerpo=None,
                 margen_ambiguedad=0.0):
        self.umbral = umbral
        self.umbral_solo_cuerpo = umbral if umbral_solo_cuerpo is None else umbral_solo_cuerpo
        self.margen_ambiguedad = margen_ambiguedad
        self.ttl = ttl_seg
        self.max_galeria = max_galeria
        self.peso_rostro = peso_rostro
        self.peso_cuerpo = peso_cuerpo
        # id_global -> {"rostro": vec|None, "cuerpo": vec|None, "ultima": t}
        self._galeria = {}
        self._siguiente_id = 1

    # -- consulta -----------------------------------------------------------

    def _puntuar(self, entrada, rostro, cuerpo):
        """Combina las similitudes disponibles ponderadas.

        Devuelve ``(score, con_rostro)`` o ``(None, False)`` si no hay señal.
        """
        sims, pesos = [], []
        con_rostro = False
        if rostro is not None and entrada.get("rostro") is not None:
            s = similitud_coseno(rostro, entrada["rostro"])
            if s is not None:
                sims.append(s)
                pesos.append(self.peso_rostro)
                con_rostro = True
        if cuerpo is not None and entrada.get("cuerpo") is not None:
            s = similitud_coseno(cuerpo, entrada["cuerpo"])
            if s is not None:
                sims.append(s)
                pesos.append(self.peso_cuerpo)
        if not sims:
            return None, False
        pesos = np.asarray(pesos, dtype=np.float32)
        return float(np.dot(sims, pesos) / pesos.sum()), con_rostro

    def buscar(self, rostro=None, cuerpo=None, t=None, excluir=()):
        """Devuelve (id_global, score) de la mejor coincidencia, o (None, mejor_score).

        ``excluir``: ids que no pueden coincidir (p.ej. personas visibles ahora).
        """
        t = time.time() if t is None else t
        self.purgar(t)
        excluir = set(excluir)
        mejor_id, mejor_score, mejor_rostro = None, -1.0, False
        segundo_score = -1.0
        for gid, entrada in self._galeria.items():
            if gid in excluir:
                continue
            s, con_rostro = self._puntuar(entrada, rostro, cuerpo)
            if s is None:
                continue
            if s > mejor_score:
                segundo_score = mejor_score
                mejor_id, mejor_score, mejor_rostro = gid, s, con_rostro
            elif s > segundo_score:
                segundo_score = s
        if mejor_id is None:
            return None, mejor_score
        umbral = self.umbral if mejor_rostro else self.umbral_solo_cuerpo
        if mejor_score < umbral:
            return None, mejor_score
        if mejor_score - segundo_score < self.margen_ambiguedad:
            return None, mejor_score  # dos candidatos casi iguales: dudoso
        return mejor_id, mejor_score

    # -- actualización ------------------------------------------------------

    def agregar(self, rostro=None, cuerpo=None, t=None):
        """Registra una identidad nueva. Devuelve su id_global."""
        t = time.time() if t is None else t
        # Nunca reutilizar un id ya presente (p.ej. un ID_Persona de la BD
        # asignado con reasignar_id): pisaría a otra identidad.
        while self._siguiente_id in self._galeria:
            self._siguiente_id += 1
        gid = self._siguiente_id
        self._siguiente_id += 1
        self._galeria[gid] = {
            "rostro": _normalizar(rostro) if rostro is not None else None,
            "cuerpo": _normalizar(cuerpo) if cuerpo is not None else None,
            "ultima": t,
        }
        self._limitar_tamano()
        return gid

    def actualizar(self, gid, rostro=None, cuerpo=None, t=None, alfa=0.3):
        """Refresca los rasgos de una identidad con media móvil exponencial."""
        t = time.time() if t is None else t
        if gid not in self._galeria:
            return
        entrada = self._galeria[gid]
        entrada["ultima"] = t
        for clave, nuevo in (("rostro", rostro), ("cuerpo", cuerpo)):
            if nuevo is None:
                continue
            nuevo_n = _normalizar(nuevo)
            if nuevo_n is None:
                continue
            if entrada[clave] is None:
                entrada[clave] = nuevo_n
            else:
                mezcla = (1 - alfa) * entrada[clave] + alfa * nuevo_n
                entrada[clave] = _normalizar(mezcla)

    def emparejar_o_crear(self, rostro=None, cuerpo=None, t=None, excluir=()):
        """Atajo: busca; si coincide actualiza y devuelve (id, False=no es nuevo);
        si no, crea y devuelve (id, True=es nuevo)."""
        gid, _ = self.buscar(rostro, cuerpo, t, excluir=excluir)
        if gid is not None:
            self.actualizar(gid, rostro, cuerpo, t)
            return gid, False
        gid = self.agregar(rostro, cuerpo, t)
        return gid, True

    # -- mantenimiento ------------------------------------------------------

    def reasignar_id(self, id_viejo, id_nuevo):
        """Renombra una identidad (p.ej. al ID_Persona que asigna la BD).

        Devuelve el id final. Si ``id_nuevo`` ya pertenece a otra identidad se
        lanza ``ValueError`` en lugar de devolver silenciosamente un id que no
        coincide con la base de datos.
        """
        if id_viejo == id_nuevo:
            return id_nuevo
        if id_viejo not in self._galeria:
            raise KeyError(f"La identidad {id_viejo} no está en la galería.")
        if id_nuevo in self._galeria:
            raise ValueError(f"El id {id_nuevo} ya pertenece a otra identidad.")
        self._galeria[id_nuevo] = self._galeria.pop(id_viejo)
        # Los ids locales futuros no deben chocar con los ids de la BD.
        if isinstance(id_nuevo, int):
            self._siguiente_id = max(self._siguiente_id, id_nuevo + 1)
        return id_nuevo

    def eliminar(self, gid):
        """Quita una identidad (p.ej. si no se pudo guardar en la BD)."""
        self._galeria.pop(gid, None)

    def purgar(self, t=None):
        t = time.time() if t is None else t
        if self.ttl <= 0:
            return
        vencidos = [g for g, e in self._galeria.items() if t - e["ultima"] > self.ttl]
        for g in vencidos:
            del self._galeria[g]

    def _limitar_tamano(self):
        if len(self._galeria) <= self.max_galeria:
            return
        # Elimina las identidades vistas hace más tiempo.
        sobran = len(self._galeria) - self.max_galeria
        por_antiguedad = sorted(self._galeria.items(), key=lambda kv: kv[1]["ultima"])
        for g, _ in por_antiguedad[:sobran]:
            del self._galeria[g]

    def __len__(self):
        return len(self._galeria)


# ---------------------------------------------------------------------------
# Extracción de rasgos (usa cv2 / DeepFace; importación perezosa)
# ---------------------------------------------------------------------------

def _deepface():
    """DeepFace compartido con analisis.py (se importa y valida una sola vez)."""
    from analisis import obtener_deepface
    return obtener_deepface()


def histograma_cuerpo(imagen_bgr, bins=(8, 8, 8)):
    """Descriptor de apariencia: histograma HSV normalizado del recorte."""
    import cv2

    if imagen_bgr is None or imagen_bgr.size == 0:
        return None
    hsv = cv2.cvtColor(imagen_bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, bins,
                        [0, 180, 0, 256, 0, 256])
    cv2.normalize(hist, hist)
    return hist.flatten().astype(np.float32)


def embedding_rostro(imagen_bgr, modelo="Facenet"):
    """Embedding facial con DeepFace. None si no hay rostro detectable."""
    deepface = _deepface()
    if deepface is None:
        return None
    try:
        reps = deepface.represent(
            imagen_bgr,
            model_name=modelo,
            enforce_detection=True,   # exige un rostro real para no ensuciar la galería
            detector_backend="opencv",
        )
        if reps:
            return np.asarray(reps[0]["embedding"], dtype=np.float32)
    except Exception:  # noqa: BLE001 - sin rostro o error -> sin embedding
        return None
    return None


def extraer_rasgos(imagen_bgr, con_rostro=True):
    """Devuelve (rostro_vec|None, cuerpo_vec|None) para alimentar la galería."""
    cuerpo = histograma_cuerpo(imagen_bgr)
    rostro = embedding_rostro(imagen_bgr) if con_rostro else None
    return rostro, cuerpo
