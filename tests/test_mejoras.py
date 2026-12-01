"""Pruebas de configuración, cámara (sin hardware), ReID y base de datos.

No requieren cámara, MySQL ni modelos de IA.
Ejecutar:  python -m unittest discover -s tests -v
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import config  # noqa: E402
from config import (ErrorConfig, cargar_config, config_para_mostrar,  # noqa: E402
                    ocultar_credenciales, ruta_proyecto)
from camara import (FuenteVideo, backends_usb, buscar_videos,  # noqa: E402
                    construir_origen)
from database import BaseDatos  # noqa: E402
from reid import GaleriaReID  # noqa: E402


class _TmpDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        # Aísla las pruebas de las variables CONTADOR_* del equipo.
        self._env = mock.patch.dict(
            os.environ, {k: v for k, v in os.environ.items()
                         if not k.startswith("CONTADOR_")}, clear=True)
        self._env.start()

    def tearDown(self):
        self._env.stop()
        shutil.rmtree(self.dir, ignore_errors=True)

    def escribir_config(self, datos):
        ruta = os.path.join(self.dir, "config.json")
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(datos, f)
        return ruta


class TestConfig(_TmpDir):
    def test_ejemplo_es_valido_y_sin_password(self):
        with open(config.RUTA_EJEMPLO, encoding="utf-8") as f:
            ejemplo = json.load(f)
        self.assertEqual(ejemplo["base_datos"]["password"], "")
        cfg = cargar_config(config.RUTA_EJEMPLO, crear_si_falta=False)
        self.assertEqual(cfg["camara"]["tipo"], "usb")

    def test_falta_archivo_usa_defaults(self):
        cfg = cargar_config(os.path.join(self.dir, "no_existe.json"), crear_si_falta=False)
        self.assertEqual(cfg["base_datos"]["nombre_bd"], "practica")

    def test_crea_config_desde_ejemplo(self):
        ruta = os.path.join(self.dir, "config.json")
        cargar_config(ruta, crear_si_falta=True)
        self.assertTrue(os.path.exists(ruta))

    def test_json_invalido_lanza_error(self):
        ruta = os.path.join(self.dir, "config.json")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("{ no es json")
        with self.assertRaises(ErrorConfig):
            cargar_config(ruta)

    def test_valores_invalidos_se_reportan_juntos(self):
        ruta = self.escribir_config({
            "camara": {"tipo": "webcam"},
            "base_datos": {"backend": "oracle", "puerto": 99999,
                           "nombre_bd": "x; DROP TABLE personas"},
            "conteo": {"posicion_relativa": 2},
        })
        with self.assertRaises(ErrorConfig) as ctx:
            cargar_config(ruta)
        msg = str(ctx.exception)
        for fragmento in ("camara.tipo", "base_datos.backend", "puerto",
                          "nombre_bd", "posicion_relativa"):
            self.assertIn(fragmento, msg)

    def test_http_sin_url_es_error(self):
        ruta = self.escribir_config({"camara": {"tipo": "http", "url": ""}})
        with self.assertRaises(ErrorConfig):
            cargar_config(ruta)

    def test_variables_de_entorno_tienen_prioridad(self):
        ruta = self.escribir_config({"base_datos": {"password": "del_archivo"}})
        with mock.patch.dict(os.environ, {"CONTADOR_DB_PASSWORD": "de_entorno",
                                          "CONTADOR_DB_PUERTO": "3307"}):
            cfg = cargar_config(ruta)
        self.assertEqual(cfg["base_datos"]["password"], "de_entorno")
        self.assertEqual(cfg["base_datos"]["puerto"], 3307)

    def test_rutas_relativas_al_proyecto(self):
        ruta = self.escribir_config({"base_datos": {"sqlite_archivo": "datos/x.db"}})
        cfg = cargar_config(ruta)
        self.assertEqual(cfg["base_datos"]["sqlite_archivo"],
                         os.path.normpath(os.path.join(config.DIR_PROYECTO, "datos", "x.db")))
        absoluta = os.path.join(self.dir, "y.db")
        self.assertEqual(ruta_proyecto(absoluta), os.path.normpath(absoluta))

    def test_defaults_no_se_mutan(self):
        cfg = cargar_config(os.path.join(self.dir, "nada.json"), crear_si_falta=False)
        cfg["camara"]["fuente"] = 7
        self.assertEqual(config.CONFIG_POR_DEFECTO["camara"]["fuente"], 0)

    def test_ocultar_credenciales(self):
        self.assertEqual(ocultar_credenciales("rtsp://admin:secreta@10.0.0.2:554/s1"),
                         "rtsp://admin:***@10.0.0.2:554/s1")
        self.assertEqual(ocultar_credenciales("http://10.0.0.2:8080/video"),
                         "http://10.0.0.2:8080/video")
        cfg = cargar_config(os.path.join(self.dir, "nada.json"), crear_si_falta=False)
        cfg["base_datos"]["password"] = "x"
        self.assertEqual(config_para_mostrar(cfg)["base_datos"]["password"], "***")
        self.assertEqual(cfg["base_datos"]["password"], "x")


class _Cv2Falso:
    CAP_ANY, CAP_DSHOW, CAP_MSMF, CAP_V4L2, CAP_AVFOUNDATION = 0, 700, 1400, 200, 1200


class TestCamaraSinHardware(_TmpDir):
    def test_backends_por_sistema(self):
        cv2 = _Cv2Falso()
        self.assertEqual(backends_usb(cv2, "auto", "Windows"), [700, 1400, 0])
        self.assertEqual(backends_usb(cv2, "auto", "Darwin"), [1200, 0])
        self.assertEqual(backends_usb(cv2, "auto", "Linux"), [200, 0])
        self.assertEqual(backends_usb(cv2, "msmf", "Windows"), [1400, 0])
        self.assertEqual(backends_usb(cv2, "auto", "OtroSO"), [0])

    def test_construir_origen(self):
        self.assertEqual(construir_origen({"tipo": "usb", "fuente": "1"}), 1)
        self.assertEqual(construir_origen({"tipo": "rtsp", "url": "rtsp://h/s"}), "rtsp://h/s")
        with self.assertRaises(ValueError):
            construir_origen({"tipo": "http", "url": ""})
        with self.assertRaises(ValueError):
            construir_origen({"tipo": "usb", "fuente": "abc"})

    def test_archivo_de_video_termina_sin_reconectar(self):
        import cv2
        ruta = os.path.join(self.dir, "prueba.avi")
        escritor = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 48))
        if not escritor.isOpened():
            self.skipTest("Este OpenCV no puede escribir video MJPG.")
        for _ in range(5):
            escritor.write(np.zeros((48, 64, 3), dtype=np.uint8))
        escritor.release()

        with FuenteVideo({"tipo": "archivo", "archivo": ruta, "reconectar": True}) as f:
            self.assertTrue(f.abierto())
            leidos = 0
            while True:
                ok, frame = f.leer()
                if not ok:
                    break
                leidos += 1
            self.assertEqual(leidos, 5)
            # Tiempo del video (5 frames a 10 fps), no la hora del reloj.
            self.assertAlmostEqual(f.tiempo(), 0.5)


class TestBuscarVideos(_TmpDir):
    def _tocar(self, *partes):
        ruta = os.path.join(self.dir, *partes)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        open(ruta, "wb").close()
        return ruta

    def test_carpeta_archivos_y_problemas(self):
        b = self._tocar("vids", "b.MP4")
        a = self._tocar("vids", "a.avi")
        self._tocar("vids", "notas.txt")
        self._tocar("vids", "sub", "c.mp4")           # subcarpeta: no se recorre
        suelto = self._tocar("d.mov")
        texto = self._tocar("e.txt")
        os.makedirs(os.path.join(self.dir, "vacia"))
        videos, problemas = buscar_videos([
            os.path.join(self.dir, "vids"), suelto, a,  # 'a' repetido
            texto, os.path.join(self.dir, "vacia"), os.path.join(self.dir, "no.mp4")])
        self.assertEqual(videos, [a, b, suelto])
        self.assertEqual(len(problemas), 3)


class TestProcesarVideos(_TmpDir):
    def test_cada_video_es_una_sesion_y_esc_detiene(self):
        import main
        cfg = cargar_config(os.path.join(self.dir, "nada.json"), crear_si_falta=False)
        vistos = []

        def falso_ejecutar(cfg_v, titulo=None, resumen=None):
            vistos.append(cfg_v["camara"]["archivo"])
            resumen.update(entradas=1, salidas=0, personas_unicas=1,
                           cancelado=len(vistos) == 2)
            return 0

        rutas = [self._video(n) for n in ("v1.avi", "v2.avi", "v3.avi")]
        with mock.patch.object(main, "ejecutar", side_effect=falso_ejecutar):
            self.assertEqual(main.procesar_videos(cfg, rutas), 0)
        self.assertEqual(vistos, rutas[:2])           # ESC en el 2.º omite el 3.º
        self.assertEqual(cfg["camara"]["tipo"], "usb")  # no muta la config base

    def _video(self, nombre):
        ruta = os.path.join(self.dir, nombre)
        open(ruta, "wb").close()
        return ruta


class TestReIDConIdsDeBD(unittest.TestCase):
    def test_id_local_no_pisa_identidad_existente(self):
        """Regresión: con la BD ya poblada, un id local nuevo no debe
        sobrescribir a una identidad que ya usa ese ID_Persona."""
        g = GaleriaReID(umbral=0.9, ttl_seg=0)
        vectores = np.eye(20, dtype=np.float32)
        siguiente_id_bd = 11  # la BD ya tenía 10 personas
        asignados = []
        for i in range(12):
            gid, nuevo = g.emparejar_o_crear(rostro=vectores[i], t=i)
            self.assertTrue(nuevo)
            asignados.append(g.reasignar_id(gid, siguiente_id_bd))
            siguiente_id_bd += 1
        self.assertEqual(len(g), 12)
        self.assertEqual(asignados, list(range(11, 23)))
        # Cada identidad sigue reconociéndose con su propio id.
        for i, esperado in enumerate(asignados):
            gid, _ = g.buscar(rostro=vectores[i], t=100)
            self.assertEqual(gid, esperado)

    def test_persona_en_pantalla_no_puede_coincidir(self):
        g = GaleriaReID(umbral=0.6)
        a = g.agregar(cuerpo=[1, 0, 0], t=0)
        # Idéntica en ropa, pero 'a' está visible ahora: debe ser otra persona.
        gid, nuevo = g.emparejar_o_crear(cuerpo=[1, 0, 0], t=1, excluir={a})
        self.assertTrue(nuevo)
        self.assertNotEqual(gid, a)
        # Sin exclusión, solo 'a' disponible: coincide con ella.
        self.assertEqual(g.buscar(cuerpo=[1, 0, 0], t=2, excluir={gid})[0], a)

    def test_solo_ropa_exige_mas_similitud_que_con_rostro(self):
        g = GaleriaReID(umbral=0.6, umbral_solo_cuerpo=0.95,
                        peso_rostro=0.5, peso_cuerpo=0.5)
        cuerpo_parecido = [0.8, 0.6, 0.0]   # coseno 0.8 con [1, 0, 0]
        a = g.agregar(rostro=[0, 0, 1], cuerpo=[1, 0, 0], t=0)
        self.assertIsNone(g.buscar(cuerpo=cuerpo_parecido, t=1)[0])
        # Con el mismo rostro, el umbral normal basta.
        self.assertEqual(g.buscar(rostro=[0, 0, 1], cuerpo=cuerpo_parecido, t=1)[0], a)

    def test_empate_entre_candidatos_crea_persona_nueva(self):
        g = GaleriaReID(umbral=0.5, margen_ambiguedad=0.05)
        g.agregar(cuerpo=[1, 0.10, 0], t=0)
        g.agregar(cuerpo=[1, 0.12, 0], t=0)
        self.assertIsNone(g.buscar(cuerpo=[1, 0.11, 0], t=1)[0])
        claro = g.agregar(cuerpo=[0, 0, 1], t=0)
        self.assertEqual(g.buscar(cuerpo=[0, 0.05, 1], t=1)[0], claro)

    def test_reasignar_a_id_ocupado_falla(self):
        g = GaleriaReID()
        a = g.agregar(rostro=[1, 0], t=0)
        b = g.agregar(rostro=[0, 1], t=0)
        with self.assertRaises(ValueError):
            g.reasignar_id(b, a)
        g.eliminar(b)
        self.assertEqual(len(g), 1)


class TestBaseDatos(_TmpDir):
    def _cfg(self, archivo):
        cfg = cargar_config(os.path.join(self.dir, "nada.json"), crear_si_falta=False)
        cfg["base_datos"]["backend"] = "sqlite"
        cfg["base_datos"]["sqlite_archivo"] = archivo
        return cfg

    def test_context_manager_cierra_conexion(self):
        archivo = os.path.join(self.dir, "sub", "p.db")  # crea la carpeta
        with BaseDatos(self._cfg(archivo)) as bd:
            bd.guardar_persona(genero="Mujer")
        self.assertIsNone(bd.conn)
        self.assertTrue(os.path.exists(archivo))

    def test_sesiones_e_ids_consecutivos(self):
        archivo = os.path.join(self.dir, "p.db")
        with BaseDatos(self._cfg(archivo)) as bd1:
            ids = [bd1.guardar_persona() for _ in range(3)]
            reg1 = bd1.id_registro
        with BaseDatos(self._cfg(archivo)) as bd2:
            self.assertEqual(bd2.id_registro, reg1 + 1)
            self.assertEqual(bd2.guardar_persona(), ids[-1] + 1)

    def test_no_altera_tablas_existentes(self):
        """Una BD con el esquema antiguo (sin FK) se usa tal cual."""
        archivo = os.path.join(self.dir, "vieja.db")
        conn = sqlite3.connect(archivo)
        conn.execute("CREATE TABLE personas (ID_Persona INTEGER PRIMARY KEY, "
                     "Genero_Aproximado VARCHAR(50), Edad_Aproximada INT, "
                     "Color_Aproximado VARCHAR(100), Corte_Cabello VARCHAR(100), "
                     "Altura_Aproximada DECIMAL(5,2))")
        conn.execute("INSERT INTO personas (ID_Persona, Genero_Aproximado) VALUES (5,'Hombre')")
        conn.commit()
        conn.close()
        with BaseDatos(self._cfg(archivo)) as bd:
            self.assertEqual(bd.guardar_persona(), 6)
            self.assertEqual(bd.resumen()["personas_unicas"], 2)

    def test_mysql_caido_cae_a_sqlite(self):
        archivo = os.path.join(self.dir, "respaldo.db")
        cfg = self._cfg(archivo)
        cfg["base_datos"]["backend"] = "mysql"
        with mock.patch("database.conectar_mysql", side_effect=OSError("sin servidor")):
            with BaseDatos(cfg) as bd:
                self.assertEqual(bd.backend, "sqlite")
                bd.guardar_persona()
        self.assertTrue(os.path.exists(archivo))

    def test_error_hace_rollback_y_no_deja_cursor_abierto(self):
        archivo = os.path.join(self.dir, "p.db")
        with BaseDatos(self._cfg(archivo)) as bd:
            with self.assertRaises(sqlite3.Error):
                with bd._cursor(commit=True) as cur:
                    cur.execute("INSERT INTO personas (ID_Persona) VALUES (1)")
                    cur.execute("INSERT INTO personas (ID_Persona) VALUES (1)")  # PK duplicada
            self.assertEqual(bd.resumen()["personas_unicas"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
