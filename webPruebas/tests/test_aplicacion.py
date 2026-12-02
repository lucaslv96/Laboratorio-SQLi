"""Pruebas sin MySQL: HTTP real de Flask; ejecución SQL sustituida por dobles."""
from decimal import Decimal
from datetime import datetime
from html.parser import HTMLParser
import json
import logging
from unittest import TestCase
from unittest.mock import patch
from werkzeug.datastructures import MultiDict

from app import create_app
from consultas import CASOS, VERSIONES, ejecutar, plantilla
from database.conexion import ErrorBD, ErrorConexion, conectar


class Pagina(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.formularios = []
        self.resultado = ""
        self.en_resultado = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.formularios.append(attrs)
        if tag == "script" and attrs.get("id") == "resultado-inicial":
            self.en_resultado = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.en_resultado = False

    def handle_data(self, data):
        if self.en_resultado:
            self.resultado += data


class AplicacionTests(TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SQLI_VERSION": "ambas"})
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
        for recurso in ("app.js", "exportacion.js", "style.css"):
            with self.client.get(f"/static/{recurso}") as archivo:
                self.assertEqual(archivo.status_code, 200)

    def test_formularios_convencionales_por_caso_y_version(self):
        with patch("app.ejecutar", return_value=(["dato"], [["ficticio"]])) as ejecutar_sql:
            for version in VERSIONES:
                for caso in CASOS:
                    with self.subTest(version=version, caso=caso):
                        url = f"/consultas/{version}/{caso}"
                        html = self.client.get(url).get_data(as_text=True)
                        for form in Pagina(html).formularios:
                            self.assertEqual(form["method"], "post")
                            self.assertEqual(form["action"], f"/consultas/{version}/{form['data-caso']}")
                        ejecutar_sql.assert_not_called()
                        entrada = "  ficticio á & + \n"
                        respuesta = self.client.post(url, data={"entrada": entrada})
                        self.assertEqual(respuesta.status_code, 200)
                        datos = json.loads(Pagina(respuesta.get_data(as_text=True)).resultado)
                        self.assertEqual(datos["entrada"], entrada)
                        self.assertEqual(datos["version"], version)
                        self.assertEqual(datos["caso"], caso)
                        self.assertEqual(datos["estado_http"], respuesta.status_code)
                        self.assertIsNotNone(datetime.fromisoformat(datos["fecha"]).tzinfo)
                        self.assertGreaterEqual(datos["tiempo_ms"], 0)
                        self.assertEqual(datos["filas"], [] if caso in ("booleana", "temporal") else [["ficticio"]])
                        ejecutar_sql.assert_called_once_with(self.app.config, version, caso, entrada)
                        ejecutar_sql.reset_mock()

    def test_post_formulario_valida_entrada_antes_de_ejecutar(self):
        with patch("app.ejecutar") as consulta:
            for datos in ({}, {"entrada": "x" * 2001},
                          MultiDict([("entrada", "1"), ("entrada", "2")])):
                self.assertEqual(self.client.post("/consultas/corregidas/union", data=datos).status_code, 400)
            for url in ("/consultas/otra/union", "/consultas/corregidas/otro"):
                self.assertEqual(self.client.post(url, data={"entrada": "1"}).status_code, 404)
            consulta.assert_not_called()

    def test_formulario_respeta_canales_y_estado_de_error(self):
        for version in VERSIONES:
            for caso in CASOS:
                url = f"/consultas/{version}/{caso}"
                with self.subTest(caso=caso, version=version):
                    with patch("app.ejecutar", side_effect=ErrorBD("DETALLE-PRIVADO")):
                        html = self.client.post(url, data={"entrada": "1"}).get_data(as_text=True)
                        self.assertEqual("DETALLE-PRIVADO" in html,
                                         caso == "errores" and version == "vulnerables")
                    with patch("app.ejecutar", side_effect=ErrorConexion("DETALLE-PRIVADO")):
                        respuesta = self.client.post(url, data={"entrada": "1"})
                        self.assertEqual(respuesta.status_code, 503)
                        datos = json.loads(Pagina(respuesta.get_data(as_text=True)).resultado)
                        self.assertEqual(datos["estado_http"], 503)
                        self.assertNotIn("DETALLE-PRIVADO", respuesta.get_data(as_text=True))

    def test_resultado_html_escapa_entrada_y_filas(self):
        entrada = '</script><img src=x onerror="alert(1)">'
        with patch("app.ejecutar", return_value=(["dato"], [[entrada]])):
            html = self.client.post("/consultas/corregidas/union", data={"entrada": entrada}).get_data(as_text=True)
        self.assertNotIn(entrada, html)
        self.assertEqual(json.loads(Pagina(html).resultado)["entrada"], entrada)

    def test_fuera_banda_retirado_sin_conexion_y_etiqueta_en_banda(self):
        with patch("app.conectar") as conexion, patch("app.ejecutar") as consulta:
            for metodo in (self.client.get, self.client.delete):
                respuesta = metodo("/api/fuera-banda")
                self.assertEqual(respuesta.status_code, 410)
                self.assertFalse(respuesta.get_json()["disponible"])
            html = self.client.get("/").get_data(as_text=True)
            self.assertIn("Informes: consulta en banda", html)
            self.assertNotIn("lab_emitir", html)
            self.assertNotIn('id="receptor-eventos"', html)
            conexion.assert_not_called()
            consulta.assert_not_called()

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
        with patch("app.ejecutar") as consulta:
            for contenido, esperado in (("{", 400), ("x" * 17000, 413)):
                respuesta = self.client.post("/api/ejecutar", data=contenido,
                                             content_type="application/json")
                self.assertEqual(respuesta.status_code, esperado)
                self.assertTrue(respuesta.is_json)
                self.assertIn("mensaje", respuesta.get_json())
            consulta.assert_not_called()

    def test_api_errores_http_son_json_y_conservan_cabeceras(self):
        for ruta, estado in (("/api/no-existe", 404), ("/api/ejecutar", 405)):
            respuesta = self.client.get(ruta)
            self.assertEqual(respuesta.status_code, estado)
            self.assertEqual(respuesta.get_json()["estado_http"], estado)
            if estado == 405:
                self.assertIn("POST", respuesta.headers["Allow"])
        self.assertEqual(self.client.get("/no-existe").mimetype, "text/html")

    def test_limites_y_texto_literal_en_formulario_y_api(self):
        with patch("app.ejecutar", return_value=(["dato"], [])) as consulta:
            for entrada in ("", "x" * 2000, "  á & + % _ \\ \n", "O'Reilly"):
                for via in ("formulario", "multipart", "api"):
                    with self.subTest(via=via, longitud=len(entrada)):
                        if via == "api":
                            respuesta = self.enviar("union", "corregidas", entrada)
                            datos = respuesta.get_json()
                        else:
                            respuesta = self.client.post("/consultas/corregidas/union",
                                                         data={"entrada": entrada},
                                                         content_type=("multipart/form-data" if via == "multipart"
                                                                       else "application/x-www-form-urlencoded"))
                            datos = json.loads(Pagina(respuesta.get_data(as_text=True)).resultado)
                        self.assertEqual(respuesta.status_code, 200)
                        self.assertEqual(datos["entrada"], entrada)
                        self.assertEqual(datos["parametros"], [entrada])
                        consulta.assert_called_once_with(self.app.config, "corregidas", "union", entrada)
                        consulta.reset_mock()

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
                        self.assertEqual(datos["entrada"], entrada)
                        self.assertEqual(datos["estado_http"], respuesta.status_code)
                        self.assertIsNotNone(datetime.fromisoformat(datos["fecha"]).tzinfo)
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
        for caso in CASOS:
            for entrada in (CASOS[caso]["ejemplo"], "O'Reilly", "  á %s \\ _ \n", ""):
                with self.subTest(caso=caso, entrada=entrada), patch("consultas.conectar") as conexion:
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
