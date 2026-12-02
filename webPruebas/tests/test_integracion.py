"""Solo operaciones normales y lectura de permisos; ninguna demostración SQLi."""
import os
from unittest import TestCase, skipUnless

from app import create_app
from consultas import CASOS, VERSIONES
from database.conexion import conectar
from test_aplicacion import Pagina
import json


@skipUnless(os.environ.get("SQLI_INTEGRACION") == "1", "Requiere SQLI_INTEGRACION=1 y MySQL local")
class IntegracionMySQLTests(TestCase):
    @classmethod
    def setUpClass(cls):
        config = {"TESTING": True, "SQLI_VERSION": "ambas"}
        if os.environ.get("SQLI_TEST_DB_PORT"):
            # La prueba aislada siempre apunta a sus propias credenciales y puerto,
            # incluso si existe config_local.py con los datos del usuario.
            config.update(DB_HOST="127.0.0.1", DB_PORT=os.environ["SQLI_TEST_DB_PORT"],
                          DB_USER="sqli_lab", DB_PASSWORD="SoloLaboratorio_2026!",
                          DB_NAME="sqli_laboratorio", DB_SOCKET="")
        cls.app = create_app(config)
        cls.client = cls.app.test_client()
        estado = cls.client.get("/api/estado")
        if estado.status_code != 200:
            raise RuntimeError("No se puede validar SQL real: " + estado.get_json()["mensaje"])
        cls.estado = estado.get_json()

    def enviar(self, caso, version, entrada):
        respuesta = self.client.post("/api/ejecutar", json={
            "caso": caso, "version": version, "entrada": entrada})
        self.assertEqual(respuesta.status_code, 200, respuesta.get_json())
        return respuesta.get_json()

    def test_01_datos_iniciales(self):
        self.assertEqual(self.estado["tablas"], {"productos": 10, "usuarios": 10, "informes": 6})

    def test_02_operaciones_normales_en_las_dos_versiones(self):
        for version in VERSIONES:
            with self.subTest(version=version):
                producto = self.enviar("errores", version, "1")
                self.assertEqual(producto["filas"], [["1", "Teclado de laboratorio", "29.90"]])
                productos = self.enviar("union", version, "perifericos")
                self.assertCountEqual(productos["filas"], [
                    ["Teclado de laboratorio", "29.90"], ["Raton de laboratorio", "14.50"]])
                informe = self.enviar("fuera_banda", version, "1")
                self.assertEqual(informe["filas"], [["Informe de inventario", "Datos ficticios del primer trimestre."]])
                self.assertEqual(self.enviar("booleana", version, "ana")["mensaje"], "Registrado.")
                self.assertEqual(self.enviar("booleana", version, "nadie")["mensaje"], "No registrado.")
                for email in ("ana@example.test", "nadie@example.test"):
                    temporal = self.enviar("temporal", version, email)
                    self.assertEqual(temporal["mensaje"], "Comprobación procesada.")
                    self.assertEqual(temporal["filas"], [])
                    self.assertNotIn("error", temporal)

    def test_03_sin_coincidencias_y_apostrofo_literal(self):
        for version in VERSIONES:
            for caso in ("errores", "union", "fuera_banda"):
                with self.subTest(version=version, caso=caso):
                    resultado = self.enviar(caso, version, "999")
                    self.assertEqual(resultado["filas"], [])
                    self.assertNotIn("error", resultado)
        resultado = self.enviar("union", "corregidas", "O'Reilly")
        self.assertEqual(resultado["filas"], [])
        self.assertNotIn("error", resultado)

    def test_04_usuario_solo_lectura(self):
        with conectar(self.app.config) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("SHOW GRANTS FOR CURRENT_USER()")
                permisos = " ".join(str(fila[0]) for fila in cursor.fetchall())
                self.assertIn("GRANT SELECT ON", permisos)
                for privilegio in ("ALL PRIVILEGES", "GRANT FILE ", "INSERT", "UPDATE", "DELETE", "EXECUTE"):
                    self.assertNotIn(privilegio, permisos)

    def test_05_formularios_http_normales(self):
        for version in VERSIONES:
            for caso, ficha in CASOS.items():
                with self.subTest(version=version, caso=caso):
                    entrada = ficha["ejemplo"]
                    respuesta = self.client.post(f"/consultas/{version}/{caso}",
                                                 data={"entrada": entrada})
                    self.assertEqual(respuesta.status_code, 200)
                    resultado = json.loads(Pagina(respuesta.get_data(as_text=True)).resultado)
                    normal = self.enviar(caso, version, entrada)
                    for campo in ("caso", "version", "entrada", "sql", "parametros", "mensaje", "filas", "estado_http"):
                        self.assertEqual(resultado[campo], normal[campo])
                    self.assertNotIn("error", resultado)

    def test_06_configuracion_mysql(self):
        with conectar(self.app.config) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("SELECT VERSION(), @@local_infile, @@secure_file_priv, @@session.max_execution_time")
                version, local_infile, secure_file_priv, limite = cursor.fetchone()
                self.assertTrue(version.startswith("8.4."), version)
                self.assertEqual(local_infile, 0)
                # MySQL puede devolver el valor especial como texto "NULL".
                self.assertIn(secure_file_priv, (None, "NULL"))
                self.assertEqual(limite, 4000)

    def test_07_textos_literales_en_todas_las_consultas_corregidas(self):
        # Valores de datos: no se ejecutan demostraciones de inyección.
        for caso in CASOS:
            for entrada in ("O'Reilly", "  á %s \\ _ \n", "", "x" * 2000):
                with self.subTest(caso=caso, entrada=entrada[:20]):
                    resultado = self.enviar(caso, "corregidas", entrada)
                    self.assertEqual(resultado["parametros"], [entrada])
                    self.assertEqual(resultado["filas"], [])
                    self.assertNotIn("error", resultado)
                    if caso == "booleana":
                        self.assertEqual(resultado["mensaje"], "No registrado.")

    def test_08_modos_individuales_con_mysql(self):
        for version in VERSIONES:
            config = dict(self.app.config, SQLI_VERSION=version)
            cliente = create_app(config).test_client()
            otra = next(v for v in VERSIONES if v != version)
            for caso, ficha in CASOS.items():
                with self.subTest(version=version, caso=caso):
                    respuesta = cliente.post("/api/ejecutar", json={
                        "version": version, "caso": caso, "entrada": ficha["ejemplo"]})
                    self.assertEqual(respuesta.status_code, 200)
                    normal = self.enviar(caso, version, ficha["ejemplo"])
                    for campo in ("columnas", "filas", "mensaje", "parametros", "sql"):
                        self.assertEqual(respuesta.get_json()[campo], normal[campo])
                    self.assertEqual(cliente.get(f"/consultas/{otra}/{caso}").status_code, 404)
                    self.assertEqual(cliente.post("/api/ejecutar", json={
                        "version": otra, "caso": caso, "entrada": ficha["ejemplo"]}).status_code, 404)
