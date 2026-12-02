"""Configuración y selección de versiones con dobles; no requiere MySQL."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from flask.config import Config

from app import create_app
from consultas import CASOS, VERSIONES
from test_aplicacion import Pagina


class ConfiguracionTests(TestCase):
    def test_tres_modos_en_pagina_rutas_y_api(self):
        for modo in ("ambas", *VERSIONES):
            permitidas = VERSIONES if modo == "ambas" else (modo,)
            app = create_app({"TESTING": True, "SQLI_VERSION": modo})
            cliente = app.test_client()
            with self.subTest(modo=modo), patch("app.ejecutar", return_value=(["dato"], [])) as consulta:
                html = cliente.get("/").get_data(as_text=True)
                for form in Pagina(html).formularios:
                    self.assertIn(f"/consultas/{permitidas[0]}/", form["action"])
                for version in VERSIONES:
                    habilitada = version in permitidas
                    self.assertEqual(f'value="{version}"' in html, habilitada)
                    self.assertEqual(f'data-{version}=' in html, habilitada)
                    self.assertEqual(f'/consultas/{version}/' in html, habilitada)
                    # El JSON de plantillas tampoco incluye la versión deshabilitada.
                    self.assertEqual(f'"{version}": {{' in html, habilitada)
                    for caso in CASOS:
                        url = f"/consultas/{version}/{caso}"
                        self.assertEqual(cliente.get(url).status_code, 200 if habilitada else 404)
                        consulta.assert_not_called()
                        respuesta = cliente.post(url, data={"entrada": CASOS[caso]["ejemplo"]})
                        self.assertEqual(respuesta.status_code, 200 if habilitada else 404)
                        if habilitada:
                            consulta.assert_called_once()
                        else:
                            consulta.assert_not_called()
                        consulta.reset_mock()
                        respuesta = cliente.post("/api/ejecutar", json={
                            "version": version, "caso": caso, "entrada": CASOS[caso]["ejemplo"]})
                        self.assertEqual(respuesta.status_code, 200 if habilitada else 404)
                        self.assertTrue(respuesta.is_json)
                        if habilitada:
                            consulta.assert_called_once()
                        else:
                            consulta.assert_not_called()
                        consulta.reset_mock()
                self.assertEqual(cliente.get("/api/fuera-banda").status_code, 410)

    def test_configuracion_invalida_impide_arrancar(self):
        for valor in ("", "otra", "vulnerable", [], None, True):
            with self.subTest(modo=valor), self.assertRaisesRegex(ValueError, "SQLI_VERSION"):
                create_app({"SQLI_VERSION": valor})
        for clave in ("FLASK_PORT", "DB_PORT"):
            for valor in ("", "texto", 0, -1, 65536, 5000.5, True, None, "٥٠٠٠"):
                with self.subTest(clave=clave, valor=valor), self.assertRaisesRegex(ValueError, clave):
                    create_app({"SQLI_VERSION": "ambas", clave: valor})

    def test_prioridad_entorno_archivo_local_y_configuracion_de_prueba(self):
        original = Config.from_pyfile
        with TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "config_local.py"
            ruta.write_text('SQLI_VERSION = "corregidas"\nFLASK_PORT = 5102\n', encoding="utf-8")
            with patch.dict(os.environ, {"SQLI_VERSION": "vulnerables", "FLASK_PORT": "5101"}):
                # Leer un archivo real temporal, sin tocar config_local.py del usuario.
                with patch.object(Config, "from_pyfile", lambda config, *a, **k: False):
                    app = create_app()
                    self.assertEqual(app.config["SQLI_VERSION"], "vulnerables")
                    self.assertEqual(app.config["FLASK_PORT"], 5101)
                with patch.object(Config, "from_pyfile",
                                  lambda config, *a, **k: original(config, str(ruta))):
                    app = create_app()
                    self.assertEqual(app.config["SQLI_VERSION"], "corregidas")
                    self.assertEqual(app.config["FLASK_PORT"], 5102)
                    app = create_app({"SQLI_VERSION": "ambas", "FLASK_PORT": "5103"})
                    self.assertEqual(app.config["SQLI_VERSION"], "ambas")
                    self.assertEqual(app.config["FLASK_PORT"], 5103)
