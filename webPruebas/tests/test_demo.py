"""Página /demo y API /api/demo sin MySQL: la ejecución SQL se sustituye por dobles."""
import logging
from unittest import TestCase
from unittest.mock import patch

from app import create_app
from ataques import ATAQUES, POR_ID
from consultas import CASOS


class DemoTests(TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True, "SQLI_VERSION": "ambas"})
        self.app.logger.setLevel(logging.CRITICAL)
        self.client = self.app.test_client()

    def test_catalogo_coherente(self):
        """Cada ataque usa un caso existente, con id único y textos completos."""
        self.assertEqual(len(POR_ID), len(ATAQUES))
        for ataque in ATAQUES:
            with self.subTest(ataque=ataque.id):
                self.assertIn(ataque.caso, CASOS)
                for texto in (ataque.titulo, ataque.tecnica, ataque.entrada, ataque.objetivo,
                              ataque.vulnerable, ataque.corregida):
                    self.assertTrue(texto.strip())

    def test_pagina_demo_lista_los_ataques(self):
        """La página /demo carga y ofrece un botón por ataque."""
        respuesta = self.client.get("/demo")
        self.assertEqual(respuesta.status_code, 200)
        html = respuesta.get_data(as_text=True)
        self.assertEqual(html.count('class="ataque"'), len(ATAQUES))
        self.assertIn('href="/demo"', self.client.get("/").get_data(as_text=True))
        for recurso in ("demo.js", "demo.css"):
            with self.client.get(f"/static/{recurso}") as archivo:
                self.assertEqual(archivo.status_code, 200)

    def test_api_demo_ejecuta_las_dos_versiones_con_la_misma_entrada(self):
        """/api/demo envía la entrada del ataque a las dos versiones y añade el veredicto."""
        ataque = POR_ID["union-usuarios"]
        with patch("app.ejecutar", return_value=(["nombre", "precio"], [["ana", "120.50"]])) as sql:
            datos = self.client.post("/api/demo", json={"ataque": ataque.id}).get_json()
        self.assertEqual(datos["ataque"]["id"], ataque.id)
        self.assertEqual(set(datos["resultados"]), {"vulnerables", "corregidas"})
        vulnerable = datos["resultados"]["vulnerables"]
        self.assertIn(ataque.entrada, vulnerable["sql"])
        self.assertIn("{{entrada}}", vulnerable["plantilla"])
        self.assertIsNone(vulnerable["parametros"])
        self.assertEqual(datos["resultados"]["corregidas"]["parametros"], [ataque.entrada])
        self.assertTrue(vulnerable["comprometida"])
        self.assertEqual(sql.call_count, 2)

    def test_api_demo_entrada_modificada_sin_veredicto(self):
        """Si se edita la entrada, se ejecuta igual pero sin veredicto predefinido."""
        with patch("app.ejecutar", return_value=([], [])):
            datos = self.client.post("/api/demo", json={
                "ataque": "union-usuarios", "caso": "union", "entrada": "perifericos"}).get_json()
        self.assertIsNone(datos["ataque"])
        self.assertNotIn("comprometida", datos["resultados"]["vulnerables"])

    def test_api_demo_valida_la_peticion(self):
        """Peticiones no válidas devuelven 400 sin ejecutar SQL."""
        with patch("app.ejecutar") as sql:
            for cuerpo in ({"ataque": "otro"}, {"caso": "otro", "entrada": "1"},
                           {"caso": "union", "entrada": "x" * 2001}, {"caso": "union"}):
                with self.subTest(cuerpo=cuerpo):
                    self.assertEqual(self.client.post("/api/demo", json=cuerpo).status_code, 400)
            self.assertEqual(self.client.post("/api/demo", data="x").status_code, 400)
            sql.assert_not_called()

    def test_api_demo_respeta_el_modo_de_version(self):
        """Con SQLI_VERSION=corregidas, la demo solo ejecuta la versión corregida."""
        app = create_app({"TESTING": True, "SQLI_VERSION": "corregidas"})
        with patch("app.ejecutar", return_value=([], [])):
            datos = app.test_client().post("/api/demo", json={"ataque": "comilla"}).get_json()
        self.assertEqual(list(datos["resultados"]), ["corregidas"])
