"""Cada ataque del catálogo (ataques.py) contra MySQL real, una prueba por versión.

Son los mismos ataques que muestra la página /demo y ``comparar_versiones.py --explicar``.
En el informe HTML de pytest aparece una fila por ataque y versión con el efecto observado.
Solo se ejecutan con ``SQLI_INTEGRACION=1``.
"""
import os
from unittest import TestCase, skipUnless

from app import create_app
from ataques import ATAQUES
from test_inyeccion import configuracion_pruebas

# Efecto observado en cada prueba; conftest.py lo añade al informe HTML.
OBSERVADO = {}


def describir(resultado):
    texto = resultado["mensaje"]
    if resultado["filas"]:
        texto += f" ({len(resultado['filas'])} filas)"
    return f"{texto} · {resultado['tiempo_ms']:.0f} ms"


@skipUnless(os.environ.get("SQLI_INTEGRACION") == "1", "Requiere SQLI_INTEGRACION=1 y MySQL local")
class CatalogoAtaquesTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app(configuracion_pruebas()).test_client()
        estado = cls.client.get("/api/estado")
        if estado.status_code != 200:
            raise RuntimeError("No se puede validar SQL real: " + estado.get_json()["mensaje"])

    def lanzar(self, ataque, version):
        respuesta = self.client.post("/api/demo", json={"ataque": ataque.id})
        self.assertEqual(respuesta.status_code, 200, respuesta.get_json())
        resultado = respuesta.get_json()["resultados"][version]
        OBSERVADO[self._testMethodName] = describir(resultado)
        return resultado


def _crear_pruebas(ataque):
    def vulnerable(self):
        resultado = self.lanzar(ataque, "vulnerables")
        self.assertIsNone(resultado["parametros"])
        self.assertIn(ataque.entrada, resultado["sql"])
        self.assertEqual(resultado["comprometida"], ataque.esperado_vulnerable, resultado)

    def corregida(self):
        resultado = self.lanzar(ataque, "corregidas")
        self.assertEqual(resultado["parametros"], [ataque.entrada])
        self.assertNotIn(ataque.entrada, resultado["sql"])
        self.assertFalse(resultado["comprometida"], resultado)
        self.assertEqual(resultado["filas"], [])

    efecto = "la inyección tiene éxito" if ataque.esperado_vulnerable else "falla por defensa en profundidad"
    vulnerable.__doc__ = f"{ataque.titulo} [{ataque.tecnica}] · vulnerable: {efecto}."
    corregida.__doc__ = f"{ataque.titulo} [{ataque.tecnica}] · corregida: la entrada se trata como dato."
    nombre = ataque.id.replace("-", "_")
    setattr(CatalogoAtaquesTests, f"test_{nombre}__vulnerable", vulnerable)
    setattr(CatalogoAtaquesTests, f"test_{nombre}__corregida", corregida)


for _ataque in ATAQUES:
    _crear_pruebas(_ataque)
