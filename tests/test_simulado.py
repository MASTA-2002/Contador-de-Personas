"""Pruebas simuladas del Contador de Personas.

No requieren cámara, MySQL ni los modelos de IA: simulan detecciones y usan
SQLite temporal, de modo que toda la lógica (conteo, re-identificación,
altura y guardado en BD) se valida de forma reproducible.

Ejecutar:  python -m unittest discover -s tests
"""

import os
import sys
import tempfile
import unittest

import numpy as np

# Permite importar los módulos del proyecto al correr desde tests/.
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from conteo import ContadorLineas          # noqa: E402
from reid import GaleriaReID, similitud_coseno  # noqa: E402
from altura import (                         # noqa: E402
    altura_por_referencia, estimar_altura,
    foco_px_desde_fov, distancia_al_suelo,
)
from database import BaseDatos               # noqa: E402
from config import cargar_config            # noqa: E402


class TestConteo(unittest.TestCase):
    def setUp(self):
        self.c = ContadorLineas(orientacion="horizontal", margen=40, cooldown_seg=5.0)
        self.c.configurar_linea(ancho=1280, alto=720, posicion_relativa=0.5)  # linea=360

    def test_entrada(self):
        # Persona baja cruzando la línea de arriba hacia abajo.
        self.assertIsNone(self.c.actualizar(1, 640, 300, t=0))   # arriba
        ev = self.c.actualizar(1, 640, 420, t=1)                 # abajo
        self.assertEqual(ev, "Entrada")
        self.assertEqual(self.c.entradas, 1)
        self.assertEqual(self.c.aforo, 1)

    def test_salida(self):
        self.assertIsNone(self.c.actualizar(2, 640, 420, t=0))   # abajo
        ev = self.c.actualizar(2, 640, 300, t=1)                 # arriba
        self.assertEqual(ev, "Salida")
        self.assertEqual(self.c.salidas, 1)

    def test_cooldown_evita_recuento(self):
        self.c.actualizar(3, 640, 300, t=0)
        self.assertEqual(self.c.actualizar(3, 640, 420, t=1), "Entrada")
        # Mismo id, mismo tipo, dentro del cooldown -> no recuenta.
        self.c.actualizar(3, 640, 300, t=2)
        self.assertIsNone(self.c.actualizar(3, 640, 420, t=3))
        self.assertEqual(self.c.entradas, 1)

    def test_jitter_sobre_la_linea_no_cuenta(self):
        # Oscila dentro del margen sin cruzarlo del todo.
        self.assertIsNone(self.c.actualizar(4, 640, 350, t=0))
        self.assertIsNone(self.c.actualizar(4, 640, 370, t=1))
        self.assertIsNone(self.c.actualizar(4, 640, 350, t=2))
        self.assertEqual(self.c.entradas, 0)


class TestReID(unittest.TestCase):
    def _vec(self, base, ruido=0.0):
        v = np.array(base, dtype=np.float32)
        if ruido:
            v = v + np.random.RandomState(0).normal(0, ruido, size=v.shape)
        return v

    def test_misma_persona_se_reconoce(self):
        g = GaleriaReID(umbral=0.6, ttl_seg=1000)
        vA = self._vec([1, 0, 0, 0, 0])
        gid, nuevo = g.emparejar_o_crear(rostro=vA, t=0)
        self.assertTrue(nuevo)
        # La misma persona vuelve (vector casi idéntico) -> mismo id.
        vA2 = self._vec([0.95, 0.05, 0.0, 0.0, 0.0])
        gid2, nuevo2 = g.emparejar_o_crear(rostro=vA2, t=10)
        self.assertFalse(nuevo2)
        self.assertEqual(gid, gid2)
        self.assertEqual(len(g), 1)

    def test_personas_distintas_no_se_confunden(self):
        g = GaleriaReID(umbral=0.6, ttl_seg=1000)
        gid1, _ = g.emparejar_o_crear(rostro=self._vec([1, 0, 0, 0, 0]), t=0)
        gid2, nuevo2 = g.emparejar_o_crear(rostro=self._vec([0, 1, 0, 0, 0]), t=1)
        self.assertTrue(nuevo2)
        self.assertNotEqual(gid1, gid2)
        self.assertEqual(len(g), 2)

    def test_combina_rostro_y_cuerpo(self):
        g = GaleriaReID(umbral=0.6, peso_rostro=0.7, peso_cuerpo=0.3)
        g.emparejar_o_crear(rostro=self._vec([1, 0, 0]), cuerpo=self._vec([1, 0, 0]), t=0)
        # Sin rostro, solo apariencia corporal parecida -> aún reconoce.
        gid, nuevo = g.emparejar_o_crear(cuerpo=self._vec([0.9, 0.1, 0.0]), t=1)
        self.assertFalse(nuevo)

    def test_olvido_por_ttl(self):
        g = GaleriaReID(umbral=0.6, ttl_seg=100)
        g.emparejar_o_crear(rostro=self._vec([1, 0, 0]), t=0)
        self.assertEqual(len(g), 1)
        g.purgar(t=200)  # pasó el TTL
        self.assertEqual(len(g), 0)

    def test_similitud_coseno(self):
        self.assertAlmostEqual(similitud_coseno([1, 0], [1, 0]), 1.0, places=5)
        self.assertAlmostEqual(similitud_coseno([1, 0], [0, 1]), 0.0, places=5)
        self.assertIsNone(similitud_coseno([0, 0], [1, 0]))


class TestAltura(unittest.TestCase):
    def test_referencia_exacta(self):
        cfg = {"bbox_alto_referencia_px": 400.0, "altura_persona_referencia_cm": 170.0}
        # Una bbox del tamaño de referencia da la altura de referencia.
        self.assertAlmostEqual(altura_por_referencia(400, cfg), 170.0, places=3)
        # El doble de píxeles -> el doble de altura (proporción).
        self.assertAlmostEqual(altura_por_referencia(200, cfg), 85.0, places=3)

    def test_foco_desde_fov(self):
        # FOV 90° y 1280 px -> foco = 640 px (tan(45°)=1).
        self.assertAlmostEqual(foco_px_desde_fov(1280, 90.0), 640.0, places=1)

    def test_distancia_disminuye_al_acercarse_los_pies(self):
        foco = foco_px_desde_fov(1280, 70.0)
        d_lejos = distancia_al_suelo(380, 720, foco, 250.0, 15.0)
        d_cerca = distancia_al_suelo(680, 720, foco, 250.0, 15.0)
        self.assertIsNotNone(d_lejos)
        self.assertIsNotNone(d_cerca)
        self.assertLess(d_cerca, d_lejos)  # pies más abajo => más cerca

    def test_estimar_altura_acota_valores(self):
        cfg = {"metodo": "referencia",
               "bbox_alto_referencia_px": 400.0,
               "altura_persona_referencia_cm": 170.0}
        # bbox enorme -> altura imposible -> None (acotado a rango humano).
        self.assertIsNone(estimar_altura(0, 0, 100, 5000, 1280, 720, cfg))
        # bbox plausible -> valor en rango.
        h = estimar_altura(0, 100, 100, 500, 1280, 720, cfg)
        self.assertIsNotNone(h)
        self.assertTrue(80 <= h <= 230)


class TestBaseDatosSQLite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        cfg = cargar_config(crear_si_falta=False)
        cfg["base_datos"]["backend"] = "sqlite"
        cfg["base_datos"]["sqlite_archivo"] = self.tmp.name
        self.bd = BaseDatos(cfg)

    def tearDown(self):
        self.bd.cerrar()
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def test_guardar_persona_y_conteo(self):
        gid = self.bd.guardar_persona(genero="Hombre", edad=30,
                                      color="Azul", altura=178.0)
        self.assertIsInstance(gid, int)
        # Refinar atributos no debe duplicar la fila ni pisar con NULL.
        self.bd.actualizar_persona(gid, altura=179.0)
        # Conteo por género (registro_conteo).
        self.bd.incrementar_conteo("Hombre")
        self.bd.incrementar_conteo("Mujer")
        self.bd.incrementar_conteo("Desconocido")  # no suma (esquema solo H/M)

        r = self.bd.resumen()
        self.assertEqual(r["hombres"], 1)
        self.assertEqual(r["mujeres"], 1)
        self.assertEqual(r["total"], 2)
        self.assertEqual(r["personas_unicas"], 1)


class TestPipelineSimulado(unittest.TestCase):
    """Simula un flujo completo: detecciones -> ReID -> conteo -> BD."""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        cfg = cargar_config(crear_si_falta=False)
        cfg["base_datos"]["backend"] = "sqlite"
        cfg["base_datos"]["sqlite_archivo"] = self.tmp.name
        self.bd = BaseDatos(cfg)
        self.contador = ContadorLineas("horizontal", margen=40, cooldown_seg=5.0)
        self.contador.configurar_linea(1280, 720, 0.5)  # linea=360
        self.galeria = GaleriaReID(umbral=0.6, ttl_seg=10000)
        self.track_a_global = {}

    def tearDown(self):
        self.bd.cerrar()
        try:
            os.unlink(self.tmp.name)
        except OSError:
            pass

    def _procesar(self, track_id, rasgo, cx, cy, t, genero="Hombre"):
        """Imita un frame: resuelve identidad y cuenta el cruce."""
        if track_id not in self.track_a_global:
            gid, nuevo = self.galeria.emparejar_o_crear(rostro=rasgo, t=t)
            if nuevo:
                gid = self.galeria.reasignar_id(
                    gid, self.bd.guardar_persona(genero=genero))
            self.track_a_global[track_id] = gid
        gid = self.track_a_global[track_id]
        ev = self.contador.actualizar(gid, cx, cy, t)
        if ev == "Entrada":
            self.bd.incrementar_conteo(genero)
        return gid, ev

    def test_misma_persona_distinto_track_no_se_duplica(self):
        persona = np.array([1, 0, 0, 0, 0], dtype=np.float32)

        # 1) Track 1: la persona entra (cruza de arriba a abajo).
        self._procesar(1, persona, 640, 300, t=0)
        _, ev = self._procesar(1, persona, 640, 420, t=1)
        self.assertEqual(ev, "Entrada")

        # 2) El tracker la pierde y reaparece con track_id=99, mismo aspecto.
        #    Debe reconocerse como la MISMA persona (no crea identidad nueva).
        casi_igual = np.array([0.96, 0.04, 0, 0, 0], dtype=np.float32)
        # Sale (abajo -> arriba) pasado el cooldown.
        self._procesar(99, casi_igual, 640, 420, t=20)
        _, ev_sal = self._procesar(99, casi_igual, 640, 300, t=21)
        self.assertEqual(ev_sal, "Salida")
        # Vuelve a entrar (arriba -> abajo) más tarde: el contador sigue trabajando.
        self._procesar(99, casi_igual, 640, 300, t=40)
        gid99, ev_ent = self._procesar(99, casi_igual, 640, 420, t=41)
        self.assertEqual(ev_ent, "Entrada")

        gid1 = self.track_a_global[1]
        self.assertEqual(gid1, gid99, "Debe ser el mismo ID_Persona")

        r = self.bd.resumen()
        self.assertEqual(r["personas_unicas"], 1, "No debe duplicar la persona")
        self.assertEqual(self.contador.entradas, 2, "Cuenta cada entrada real")
        self.assertEqual(self.contador.salidas, 1, "Cuenta la salida real")
        self.assertEqual(r["hombres"], 2, "Dos entradas del mismo hombre")

    def test_personas_distintas_cuentan_separado(self):
        a = np.array([1, 0, 0, 0, 0], dtype=np.float32)
        b = np.array([0, 1, 0, 0, 0], dtype=np.float32)
        self._procesar(1, a, 640, 300, t=0, genero="Hombre")
        self._procesar(1, a, 640, 420, t=1, genero="Hombre")
        self._procesar(2, b, 640, 300, t=0, genero="Mujer")
        self._procesar(2, b, 640, 420, t=1, genero="Mujer")
        r = self.bd.resumen()
        self.assertEqual(r["personas_unicas"], 2)
        self.assertEqual(self.contador.entradas, 2)
        self.assertEqual(r["hombres"], 1)
        self.assertEqual(r["mujeres"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
