"""Pruebas sin MySQL: HTTP real de Flask; ejecución SQL sustituida por dobles."""
from decimal import Decimal
import logging
from unittest import TestCase
from unittest.mock import patch

from app import create_app
from consultas import CASOS, VERSIONES, ejecutar, plantilla
from database.conexion import ErrorBD, ErrorConexion, conectar


class AplicacionTests(TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.app.logger.setLevel(logging.CRITICAL)
        self.client = self.app.test_client()

    def enviar(self, caso="union", version="vulnerables", entrada="perifericos"):
        return self.client.post("/api/ejecutar", json={
            "caso": caso, "version": version, "entrada": entrada})

    def test_pagina_y_recursos(self):
        respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 200)
        html = respuesta.get_data(as_text=True)
        self.assertEqual(html.count('<form data-caso="'), 5)
        for caso in CASOS:
            self.assertIn(f'id="entrada-{caso}"', html)
        for recurso in ("app.js", "style.css"):
            with self.client.get(f"/static/{recurso}") as archivo:
                self.assertEqual(archivo.status_code, 200)

    def test_entradas_invalidas_no_ejecutan_sql(self):
        casos = [None, [], "texto", {}, {"caso": []},
                 {"caso": "../../database/datos", "version": "vulnerables", "entrada": "1"},
                 {"caso": "union", "version": {}, "entrada": "1"},
                 {"caso": "union", "version": "otra", "entrada": "1"},
                 {"caso": "union", "version": "vulnerables", "entrada": 1},
                 {"caso": "union", "version": "vulnerables", "entrada": "x" * 2001}]
        with patch("app.ejecutar") as consulta:
            for datos in casos:
                with self.subTest(datos=repr(datos)[:80]):
                    respuesta = self.client.post("/api/ejecutar", json=datos)
                    self.assertEqual(respuesta.status_code, 400)
            consulta.assert_not_called()

    def test_json_malformado_y_peticion_grande(self):
        self.assertEqual(self.client.post("/api/ejecutar", data="{",
                                         content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post("/api/ejecutar", data="x" * 17000,
                                         content_type="application/json").status_code, 413)

    def test_rutas_no_permiten_leer_sql_arbitrario(self):
        self.assertEqual(self.client.get("/api/ejecutar").status_code, 405)
        for version, caso in (("../database", "datos"), ("corregidas", "../datos")):
            with self.assertRaises(ValueError):
                plantilla(version, caso)

    def test_filas_y_sql_de_cada_formulario(self):
        with patch("app.ejecutar", return_value=(["dato"], [["ficticio"]])):
            for version in VERSIONES:
                for caso in CASOS:
                    with self.subTest(version=version, caso=caso):
                        entrada = CASOS[caso]["ejemplo"]
                        respuesta = self.enviar(caso, version, entrada)
                        self.assertEqual(respuesta.status_code, 200)
                        datos = respuesta.get_json()
                        if caso in ("booleana", "temporal"):
                            self.assertEqual(datos["filas"], [])
                            self.assertEqual(datos["columnas"], [])
                        else:
                            self.assertEqual(datos["filas"], [["ficticio"]])
                        if version == "corregidas":
                            self.assertEqual(datos["parametros"], [entrada])
                            self.assertEqual(datos["sql"], plantilla(version, caso))
                        else:
                            self.assertIsNone(datos["parametros"])
                            self.assertNotIn("{{entrada}}", datos["sql"])
                        self.assertGreaterEqual(datos["tiempo_ms"], 0)
                        if caso == "fuera_banda":
                            self.assertIn("pendiente", datos["aviso"])

    def test_booleana_sin_coincidencias(self):
        with patch("app.ejecutar", return_value=(["1"], [])):
            self.assertEqual(self.enviar("booleana").get_json()["mensaje"], "No registrado.")

    def test_errores_sql_no_se_confunden_con_fallo_de_conexion(self):
        with patch("app.ejecutar", side_effect=ErrorConexion("detalle privado")):
            for caso in CASOS:
                for version in VERSIONES:
                    with self.subTest(caso=caso, version=version):
                        respuesta = self.enviar(caso, version)
                        self.assertEqual(respuesta.status_code, 503)
                        datos = respuesta.get_json()
                        self.assertTrue(datos["error"])
                        self.assertEqual(datos["codigo"], "base_no_disponible")
                        self.assertNotIn("detalle privado", datos["mensaje"])

    def test_errores_solo_se_exponen_en_caso_vulnerable_por_errores(self):
        with patch("app.ejecutar", side_effect=ErrorBD("SECRETO-DE-PRUEBA")):
            for caso in CASOS:
                for version in VERSIONES:
                    with self.subTest(caso=caso, version=version):
                        respuesta = self.enviar(caso, version)
                        self.assertEqual(respuesta.status_code, 200)
                        datos = respuesta.get_json()
                        if caso == "errores" and version == "vulnerables":
                            self.assertIn("SECRETO-DE-PRUEBA", datos["mensaje"])
                        else:
                            self.assertNotIn("SECRETO-DE-PRUEBA", datos["mensaje"])
                        if caso in ("booleana", "temporal"):
                            self.assertNotIn("error", datos)
                            self.assertEqual(datos["filas"], [])

    def test_estado_no_inventa_una_conexion_correcta(self):
        with patch("app.conectar", side_effect=ErrorConexion("detalle")):
            respuesta = self.client.get("/api/estado")
            self.assertEqual(respuesta.status_code, 503)
            self.assertFalse(respuesta.get_json()["disponible"])
        with patch("app.conectar") as conexion:
            cursor = conexion.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
            cursor.fetchall.return_value = [("productos", 3), ("usuarios", 3), ("informes", 2)]
            datos = self.client.get("/api/estado").get_json()
            self.assertTrue(datos["disponible"])
            self.assertEqual(datos["tablas"], {"productos": 3, "usuarios": 3, "informes": 2})


class ConsultasTests(TestCase):
    def test_parametros_separados_y_cursor_preparado_en_cinco_casos(self):
        entrada = "' UNION SELECT nombre, saldo FROM usuarios -- "
        for caso in CASOS:
            with self.subTest(caso=caso), patch("consultas.conectar") as conexion:
                sesion = conexion.return_value.__enter__.return_value
                cursor = sesion.cursor.return_value.__enter__.return_value
                cursor.fetchall.return_value = [("dato", Decimal("12.50")), (None, 1)]
                cursor.column_names = ("nombre", "precio")
                columnas, filas = ejecutar({}, "corregidas", caso, entrada)
                sesion.cursor.assert_called_once_with(prepared=True)
                cursor.execute.assert_called_once_with(plantilla("corregidas", caso), (entrada,))
                self.assertEqual(columnas, ["nombre", "precio"])
                self.assertEqual(filas, [["dato", "12.50"], [None, "1"]])

    def test_version_vulnerable_incorpora_la_entrada(self):
        entrada = "1 OR 1=1"
        for caso in CASOS:
            with self.subTest(caso=caso), patch("consultas.conectar") as conexion:
                sesion = conexion.return_value.__enter__.return_value
                cursor = sesion.cursor.return_value.__enter__.return_value
                cursor.fetchall.return_value = []
                ejecutar({}, "vulnerables", caso, entrada)
                sesion.cursor.assert_called_once_with()
                cursor.execute.assert_called_once_with(
                    plantilla("vulnerables", caso).replace("{{entrada}}", entrada))

    def test_conexion_rechaza_destinos_externos_antes_de_importar_driver(self):
        with self.assertRaisesRegex(ErrorConexion, "dirección local"):
            with conectar({"DB_HOST": "objetivo.example.test"}):
                self.fail("No debería abrir una conexión")
