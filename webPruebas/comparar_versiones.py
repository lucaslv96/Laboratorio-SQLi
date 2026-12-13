"""Compara la versión vulnerable y la corregida con MySQL real.

Uso, desde webPruebas/ y con MySQL del laboratorio en marcha:
    python comparar_versiones.py                 # Tabla breve: entrada sugerida de cada caso
    python comparar_versiones.py --explicar      # Recorrido explicado de los 9 ataques
    python comparar_versiones.py --explicar --pausa          # Espera Intro entre ataques
    python comparar_versiones.py --explicar --ataque union-usuarios
"""
import argparse
import logging
import os
import sys
import textwrap

from app import create_app
from ataques import ATAQUES, POR_ID
from consultas import CASOS, VERSIONES

ANCHO = 88


class Estilo:
    """Colores ANSI solo cuando la salida es una terminal (y sin NO_COLOR)."""

    def __init__(self, activo):
        self.activo = activo

    def __call__(self, texto, codigo):
        return f"\033[{codigo}m{texto}\033[0m" if self.activo else texto

    def titulo(self, t): return self(t, "1")
    def tenue(self, t): return self(t, "2")
    def rojo(self, t): return self(t, "1;31")
    def verde(self, t): return self(t, "1;32")
    def ambar(self, t): return self(t, "1;33")
    def resaltado(self, t): return self(t, "7")


def resumir(resultado):
    if resultado.get("estado_http") == 503:
        return "Base de datos no disponible"
    texto = resultado["mensaje"]
    if resultado["filas"]:
        muestra = ", ".join(" | ".join(str(v) for v in fila) for fila in resultado["filas"][:3])
        texto += f" Ej.: {muestra}" + (" ..." if len(resultado["filas"]) > 3 else "")
    return f"{texto} ({resultado['tiempo_ms']:.0f} ms)"


def ejecutar(cliente, caso, version, entrada):
    return cliente.post("/api/ejecutar", json={
        "caso": caso, "version": version, "entrada": entrada}).get_json()


def tabla(cliente):
    for caso, ficha in CASOS.items():
        entrada = ficha["prueba"]["entrada"]
        print(f"\n=== {ficha['nombre']} ({caso})\nEntrada: {entrada!r}")
        for version in VERSIONES:
            print(f"  {version:<12} {resumir(ejecutar(cliente, caso, version, entrada))}")
    return 0


def parrafo(texto, sangria="   "):
    return textwrap.fill(texto, ANCHO, initial_indent=sangria, subsequent_indent=sangria)


def sql_con_entrada(resultado, entrada, estilo):
    """SQL ejecutado, con la parte que procede del usuario resaltada."""
    sql = resultado["sql"]
    if resultado["parametros"] is None:
        return sql.replace(entrada, estilo.resaltado(entrada), 1)
    return sql.replace("%s", estilo.resaltado("%s"))


def mostrar_respuesta(resultado):
    lineas = [f"Respuesta: {resultado['mensaje']}  ·  {resultado['tiempo_ms']:.0f} ms"]
    for fila in resultado["filas"][:5]:
        lineas.append("  | " + " | ".join("NULL" if v is None else str(v) for v in fila))
    if len(resultado["filas"]) > 5:
        lineas.append(f"  | ... ({len(resultado['filas'])} filas en total)")
    return "\n".join("     " + linea for linea in lineas)


def veredicto(ataque, version, comprometida, estilo):
    if comprometida:
        return estilo.rojo("✗ INYECCIÓN CON ÉXITO")
    if version == "vulnerables" and not ataque.esperado_vulnerable:
        return estilo.ambar("! BLOQUEADA POR DEFENSA EN PROFUNDIDAD")
    return estilo.verde("✓ INYECCIÓN BLOQUEADA")


def explicar(cliente, ataques, pausa, estilo):
    resumen = []
    for numero, ataque in enumerate(ataques, 1):
        print("\n" + estilo.titulo("═" * ANCHO))
        print(estilo.titulo(f" Ataque {numero}/{len(ataques)} · {ataque.titulo}")
              + estilo.tenue(f"   [{ataque.tecnica} · caso {ataque.caso}]"))
        print(estilo.titulo("═" * ANCHO))
        print(f"\n 1) Objetivo del atacante\n{parrafo(ataque.objetivo)}")
        print(f"\n 2) Entrada enviada\n   {estilo.resaltado(ataque.entrada)}")
        fila = [ataque.titulo]
        for paso, version in enumerate(VERSIONES, 3):
            resultado = ejecutar(cliente, ataque.caso, version, ataque.entrada)
            if resultado.get("estado_http") == 503:
                raise RuntimeError("La base de datos ha dejado de responder.")
            comprometida = ataque.comprometida(resultado)
            nombre = "vulnerable (concatenación)" if version == "vulnerables" else "corregida (parámetros)"
            print(f"\n {paso}) Versión {nombre}")
            print("     SQL: " + sql_con_entrada(resultado, ataque.entrada, estilo))
            if resultado["parametros"] is not None:
                print(f"     Parámetros: {resultado['parametros']!r}")
            print(mostrar_respuesta(resultado))
            print("     " + veredicto(ataque, version, comprometida, estilo))
            print(parrafo("Por qué: " + getattr(ataque, "vulnerable" if version == "vulnerables" else "corregida"), "     "))
            fila.append(comprometida)
        resumen.append(fila)
        if pausa and numero < len(ataques):
            try:
                input(estilo.tenue("\n   Pulsa Intro para el siguiente ataque…"))
            except EOFError:
                pass

    print("\n" + estilo.titulo("Resumen"))
    print(f"   {'Ataque':<44}{'Vulnerable':<14}Corregida")
    for titulo, vulnerable, corregida in resumen:
        v, c = ((estilo.rojo if comprometida else estilo.verde)(
            ("comprometida" if comprometida else "resiste").ljust(14))
            for comprometida in (vulnerable, corregida))
        print(f"   {titulo:<44}{v}{c}")
    fallos = sum(1 for _, _, corregida in resumen if corregida)
    print("\n   " + (estilo.verde("La versión corregida resiste todos los ataques.") if not fallos
                     else estilo.rojo(f"La versión corregida ha fallado en {fallos} ataques.")))
    return 1 if fallos else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--explicar", action="store_true", help="recorrido paso a paso de cada ataque")
    parser.add_argument("--pausa", action="store_true", help="con --explicar, esperar Intro entre ataques")
    parser.add_argument("--ataque", choices=sorted(POR_ID), action="append",
                        help="con --explicar, limitar a uno o varios ataques")
    parser.add_argument("--sin-color", action="store_true", help="desactivar los colores ANSI")
    args = parser.parse_args(argv)

    app = create_app({"TESTING": True, "SQLI_VERSION": "ambas"})
    app.logger.setLevel(logging.ERROR)
    cliente = app.test_client()
    if cliente.get("/api/estado").status_code != 200:
        print("MySQL no está disponible. Ejecuta antes: docker compose up -d --wait", file=sys.stderr)
        return 1
    if not args.explicar:
        return tabla(cliente)
    estilo = Estilo(sys.stdout.isatty() and not args.sin_color and "NO_COLOR" not in os.environ)
    ataques = [POR_ID[i] for i in args.ataque] if args.ataque else list(ATAQUES)
    return explicar(cliente, ataques, args.pausa, estilo)


if __name__ == "__main__":
    sys.exit(main())
