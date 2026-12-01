"""Pruebas de SQL real. Activar con SQLI_INTEGRACION=1; requieren MySQL local."""
import os
from statistics import median
from unittest import TestCase, skipUnless

from app import create_app
from consultas import VERSIONES
from database.conexion import ErrorBD, conectar


@skipUnless(os.environ.get("SQLI_INTEGRACION") == "1", "Requiere SQLI_INTEGRACION=1 y MySQL local")
class IntegracionMySQLTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app({"TESTING": True})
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
        self.assertEqual(self.estado["tablas"], {"productos": 3, "usuarios": 3, "informes": 2})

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
                self.assertIn("pendiente", informe["aviso"])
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

    def test_04_error_sql_y_correccion(self):
        vulnerable = self.enviar("errores", "vulnerables", "'")
        self.assertTrue(vulnerable["error"])
        self.assertIn("MySQL:", vulnerable["mensaje"])
        corregida = self.enviar("errores", "corregidas", "'")
        self.assertEqual(corregida["filas"], [])
        self.assertNotIn("error", corregida)

    def test_05_error_con_dato_ficticio_y_correccion(self):
        entrada = "GTID_SUBSET((SELECT secreto FROM informes WHERE id=1), '')"
        vulnerable = self.enviar("errores", "vulnerables", entrada)
        self.assertTrue(vulnerable["error"])
        self.assertIn("INFORME-FICTICIO-2026", vulnerable["mensaje"])
        corregida = self.enviar("errores", "corregidas", entrada)
        self.assertEqual(corregida["filas"], [])
        self.assertNotIn("error", corregida)

    def test_06_union_y_correccion(self):
        entrada = "' UNION ALL SELECT nombre, saldo FROM usuarios -- "
        vulnerable = self.enviar("union", "vulnerables", entrada)
        self.assertCountEqual(vulnerable["filas"], [["ana", "120.50"], ["bruno", "75.00"], ["carla", "42.25"]])
        corregida = self.enviar("union", "corregidas", entrada)
        self.assertEqual(corregida["filas"], [])
        self.assertNotIn("error", corregida)

    def test_07_condiciones_booleanas_y_correccion(self):
        for predicado, mensaje in (("'ana'", "Registrado."), ("'nadie'", "No registrado.")):
            entrada = "nadie' OR (SELECT nombre FROM usuarios WHERE id=1)=" + predicado + " -- "
            vulnerable = self.enviar("booleana", "vulnerables", entrada)
            self.assertEqual(vulnerable["mensaje"], mensaje)
            self.assertEqual(vulnerable["filas"], [])
            corregida = self.enviar("booleana", "corregidas", entrada)
            self.assertEqual(corregida["mensaje"], "No registrado.")

    def test_08_retardo_condicionado_y_correccion(self):
        entradas = ["ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)="
                    f"'{nombre}',SLEEP(0.6),0)=0) -- " for nombre in ("ana", "nadie")]
        tiempos = {"vulnerable_verdadera": [], "vulnerable_falsa": [], "corregida": []}
        for _ in range(3):
            for clave, version, entrada in (
                ("vulnerable_verdadera", "vulnerables", entradas[0]),
                ("vulnerable_falsa", "vulnerables", entradas[1]),
                ("corregida", "corregidas", entradas[0]),
            ):
                respuesta = self.enviar("temporal", version, entrada)
                self.assertEqual(respuesta["mensaje"], "Comprobación procesada.")
                self.assertEqual(respuesta["filas"], [])
                self.assertNotIn("error", respuesta)
                tiempos[clave].append(respuesta["tiempo_ms"])
        print("\nTiempos SQL reales (ms):", tiempos, flush=True)
        mediana_retardo = median(tiempos["vulnerable_verdadera"])
        for clave in ("vulnerable_falsa", "corregida"):
            self.assertGreater(mediana_retardo - median(tiempos[clave]), 350,
                               f"Retardo no demostrado; muestras: {tiempos}")

    def test_09_consulta_informes_y_correccion_sin_afirmar_fuera_banda(self):
        entrada = "0 OR 1=1"
        vulnerable = self.enviar("fuera_banda", "vulnerables", entrada)
        self.assertEqual(len(vulnerable["filas"]), 2)
        self.assertIn("pendiente", vulnerable["aviso"])
        corregida = self.enviar("fuera_banda", "corregidas", entrada)
        self.assertEqual(corregida["filas"], [])
        self.assertNotIn("error", corregida)

    def test_10_usuario_solo_lectura_y_sentencias_apiladas_bloqueadas(self):
        with conectar(self.app.config) as conexion:
            with conexion.cursor() as cursor:
                cursor.execute("SHOW GRANTS FOR CURRENT_USER()")
                permisos = " ".join(str(fila[0]) for fila in cursor.fetchall())
                self.assertIn("GRANT SELECT ON", permisos)
                for privilegio in ("ALL PRIVILEGES", "GRANT FILE ", "INSERT", "UPDATE", "DELETE", "EXECUTE"):
                    self.assertNotIn(privilegio, permisos)
        with self.assertRaises(ErrorBD):
            with conectar(self.app.config) as conexion:
                with conexion.cursor() as cursor:
                    cursor.execute("UPDATE productos SET precio=precio WHERE id=-1")
        # Dos SELECT sin cambios de datos: el segundo no debe ejecutarse.
        resultado = self.enviar("errores", "vulnerables", "1; SELECT 987654321")
        self.assertTrue(resultado.get("error"), resultado)
        self.assertNotIn("987654321", str(resultado["filas"]))
