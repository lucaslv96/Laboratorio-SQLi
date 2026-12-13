"""Demostraciones de inyección SQL contra MySQL real: antes y después de corregir.

Cada prueba envía la misma entrada maliciosa a las dos versiones y comprueba que:
- la versión **vulnerable** (concatenación de texto) se ve alterada por la entrada, y
- la versión **corregida** (consulta preparada con parámetros) la trata como un dato.

Solo se ejecutan con ``SQLI_INTEGRACION=1`` y una base del laboratorio inicializada
(``docker compose up -d --wait`` o ``bash probar_mysql_aislado.sh``).
"""
import json
import os
import statistics
import string
from time import perf_counter
from unittest import TestCase, skipUnless

from app import create_app
from consultas import CASOS
from test_aplicacion import Pagina


def configuracion_pruebas():
    config = {"TESTING": True, "SQLI_VERSION": "ambas"}
    if os.environ.get("SQLI_TEST_DB_PORT"):
        # Igual que test_integracion: la instancia aislada usa siempre sus credenciales.
        config.update(DB_HOST="127.0.0.1", DB_PORT=os.environ["SQLI_TEST_DB_PORT"],
                      DB_USER="sqli_lab", DB_PASSWORD="SoloLaboratorio_2026!",
                      DB_NAME="sqli_laboratorio", DB_SOCKET="")
    return config


USUARIOS = {  # Datos ficticios de database/datos.sql.
    "ana": "120.50", "bruno": "75.00", "carla": "42.25", "diego": "185.75",
    "elena": "260.00", "fernando": "95.30", "gabriela": "340.80", "hugo": "18.90",
    "ines": "510.10", "jorge": "67.45",
}
SECRETOS = {
    "INFORME-FICTICIO-2026", "SOLO-LABORATORIO", "COPIA-FICTICIA-2026",
    "ACCESOS-SIMULADOS-2026", "RED-DE-LABORATORIO", "AUDITORIA-FICTICIA-2026",
}


@skipUnless(os.environ.get("SQLI_INTEGRACION") == "1", "Requiere SQLI_INTEGRACION=1 y MySQL local")
class InyeccionAntesYDespuesTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(configuracion_pruebas())
        cls.client = cls.app.test_client()
        estado = cls.client.get("/api/estado")
        if estado.status_code != 200:
            raise RuntimeError("No se puede validar SQL real: " + estado.get_json()["mensaje"])

    def enviar(self, caso, version, entrada):
        respuesta = self.client.post("/api/ejecutar", json={
            "caso": caso, "version": version, "entrada": entrada})
        self.assertEqual(respuesta.status_code, 200, respuesta.get_json())
        return respuesta.get_json()

    def comprobar_corregida_como_dato(self, caso, entrada):
        """La versión corregida envía la entrada intacta como único parámetro."""
        resultado = self.enviar(caso, "corregidas", entrada)
        self.assertEqual(resultado["parametros"], [entrada])
        self.assertNotIn(entrada, resultado["sql"])
        self.assertNotIn("error", resultado)
        self.assertEqual(resultado["filas"], [])
        return resultado

    # --- En banda mediante errores -------------------------------------------------

    def test_errores_comilla_rompe_la_sintaxis_solo_en_la_vulnerable(self):
        """Errores: una comilla provoca el error 1064 solo en la vulnerable."""
        vulnerable = self.enviar("errores", "vulnerables", "'")
        self.assertTrue(vulnerable.get("error"))
        self.assertIn("1064", vulnerable["mensaje"])
        self.assertIn("SQL syntax", vulnerable["mensaje"])

        corregida = self.comprobar_corregida_como_dato("errores", "'")
        self.assertEqual(corregida["mensaje"], "Registros encontrados: 0.")

    def test_errores_extractvalue_filtra_datos_en_el_mensaje(self):
        """Errores: EXTRACTVALUE filtra el correo de ana en el mensaje de MySQL."""
        entrada = "1 AND EXTRACTVALUE(1, CONCAT(0x7e, (SELECT email FROM usuarios WHERE id=1)))"
        vulnerable = self.enviar("errores", "vulnerables", entrada)
        self.assertTrue(vulnerable.get("error"))
        # El correo de otro usuario aparece dentro del mensaje de error de MySQL.
        self.assertIn("~ana@example.test", vulnerable["mensaje"])

        corregida = self.comprobar_corregida_como_dato("errores", entrada)
        self.assertNotIn("ana@example.test", json.dumps(corregida))

    def test_errores_tautologia_devuelve_todos_los_productos(self):
        """Tautología: «0 OR 1=1» devuelve los 10 productos en la vulnerable."""
        vulnerable = self.enviar("errores", "vulnerables", "0 OR 1=1")
        self.assertEqual(len(vulnerable["filas"]), 10)
        self.comprobar_corregida_como_dato("errores", "0 OR 1=1")

    # --- En banda mediante UNION ---------------------------------------------------

    def test_union_extrae_nombres_y_saldos_de_usuarios(self):
        """UNION: extrae nombres y saldos de los 10 usuarios."""
        entrada = "' UNION ALL SELECT nombre, saldo FROM usuarios -- "
        vulnerable = self.enviar("union", "vulnerables", entrada)
        self.assertEqual(dict(vulnerable["filas"]), USUARIOS)

        self.comprobar_corregida_como_dato("union", entrada)

    def test_union_en_informes_revela_la_columna_secreto(self):
        """UNION: revela la columna oculta «secreto» de los informes."""
        entrada = "0 UNION ALL SELECT titulo, secreto FROM informes"
        vulnerable = self.enviar("fuera_banda", "vulnerables", entrada)
        self.assertEqual({fila[1] for fila in vulnerable["filas"]}, SECRETOS)

        corregida = self.comprobar_corregida_como_dato("fuera_banda", entrada)
        for secreto in SECRETOS:
            self.assertNotIn(secreto, json.dumps(corregida))

    def test_union_por_formulario_html(self):
        """UNION por el formulario HTML (POST convencional), no solo por la API."""
        entrada = "' UNION ALL SELECT nombre, email FROM usuarios -- "
        resultados = {}
        for version in ("vulnerables", "corregidas"):
            respuesta = self.client.post(f"/consultas/{version}/union", data={"entrada": entrada})
            self.assertEqual(respuesta.status_code, 200)
            resultados[version] = json.loads(Pagina(respuesta.get_data(as_text=True)).resultado)
        self.assertIn(["ana", "ana@example.test"], resultados["vulnerables"]["filas"])
        self.assertEqual(len(resultados["vulnerables"]["filas"]), 10)
        self.assertEqual(resultados["corregidas"]["filas"], [])

    # --- Ciega mediante condiciones booleanas --------------------------------------

    def test_booleana_condicion_inyectada_cambia_la_respuesta(self):
        """Ciega booleana: la condición inyectada cambia «Registrado.»."""
        verdadera = "nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='ana' -- "
        falsa = "nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='otro' -- "
        self.assertEqual(self.enviar("booleana", "vulnerables", verdadera)["mensaje"], "Registrado.")
        self.assertEqual(self.enviar("booleana", "vulnerables", falsa)["mensaje"], "No registrado.")

        for entrada in (verdadera, falsa):
            corregida = self.comprobar_corregida_como_dato("booleana", entrada)
            self.assertEqual(corregida["mensaje"], "No registrado.")

    def extraer_a_ciegas(self, version, consulta, longitud):
        """Reconstruye un texto carácter a carácter usando solo Registrado/No registrado."""
        alfabeto = string.ascii_lowercase + string.digits + "@._-"
        extraido = ""
        for posicion in range(1, longitud + 1):
            for caracter in alfabeto:
                entrada = (f"nadie' OR SUBSTRING(({consulta}), {posicion}, 1) = "
                           f"'{caracter}' -- ")
                if self.enviar("booleana", version, entrada)["mensaje"] == "Registrado.":
                    extraido += caracter
                    break
            else:
                return extraido
        return extraido

    def test_booleana_extraccion_ciega_del_correo(self):
        """Ciega booleana: reconstruye bruno@example.test carácter a carácter."""
        consulta = "SELECT email FROM usuarios WHERE id=2"
        self.assertEqual(self.extraer_a_ciegas("vulnerables", consulta, 18), "bruno@example.test")
        self.assertEqual(self.extraer_a_ciegas("corregidas", consulta, 18), "")

    # --- Ciega mediante retardos temporales ----------------------------------------

    def mediana_ms(self, version, entrada, muestras=3):
        tiempos = []
        for _ in range(muestras):
            inicio = perf_counter()
            resultado = self.enviar("temporal", version, entrada)
            tiempos.append((perf_counter() - inicio) * 1000)
            self.assertEqual(resultado["mensaje"], "Comprobación procesada.")
            self.assertEqual(resultado["filas"], [])
        return statistics.median(tiempos)

    def test_temporal_sleep_solo_retrasa_la_vulnerable(self):
        """Ciega temporal: SLEEP(0.6) retrasa solo la vulnerable (medianas)."""
        normal = "ana@example.test"
        retardo = ("ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)='ana',"
                   "SLEEP(0.6),0)=0) -- ")
        sin_retardo = retardo.replace("='ana'", "='otro'")
        for version in ("vulnerables", "corregidas"):
            self.mediana_ms(version, normal, muestras=1)  # Calentamiento.

        base = self.mediana_ms("vulnerables", normal)
        self.assertGreater(self.mediana_ms("vulnerables", retardo) - base, 450)
        self.assertLess(self.mediana_ms("vulnerables", sin_retardo) - base, 300)

        base = self.mediana_ms("corregidas", normal)
        self.assertLess(self.mediana_ms("corregidas", retardo) - base, 300)
        self.comprobar_corregida_como_dato("temporal", retardo)

    # --- Defensa en profundidad -----------------------------------------------------

    def test_sentencias_apiladas_no_modifican_datos_ni_en_la_vulnerable(self):
        """Apiladas: «; DELETE» no borra nada ni en la vulnerable."""
        # La inyección existe, pero MULTI_STATEMENTS está desactivado y la cuenta
        # solo tiene SELECT: el intento de borrado falla en las dos versiones.
        entrada = "1; DELETE FROM productos"
        vulnerable = self.enviar("errores", "vulnerables", entrada)
        self.assertTrue(vulnerable.get("error"))
        self.comprobar_corregida_como_dato("errores", entrada)
        estado = self.client.get("/api/estado").get_json()
        self.assertEqual(estado["tablas"]["productos"], 10)

    # --- Coherencia con las entradas sugeridas en la interfaz -----------------------

    def test_entradas_sugeridas_en_la_interfaz(self):
        """Las entradas sugeridas en la interfaz se comportan como se indica."""
        esperado = {
            "errores": lambda r: "1064" in r["mensaje"],
            "union": lambda r: len(r["filas"]) == 10,
            "fuera_banda": lambda r: {f[1] for f in r["filas"]} == SECRETOS,
            "booleana": lambda r: r["mensaje"] == "Registrado.",
            "temporal": lambda r: r["tiempo_ms"] >= 550,
        }
        for caso, ficha in CASOS.items():
            entrada = ficha["prueba"]["entrada"]
            with self.subTest(caso=caso):
                self.assertTrue(esperado[caso](self.enviar(caso, "vulnerables", entrada)))
                corregida = self.comprobar_corregida_como_dato(caso, entrada)
                if caso == "booleana":
                    self.assertEqual(corregida["mensaje"], "No registrado.")
