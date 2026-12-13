"""Ejecuta la entrada sugerida de cada caso en las dos versiones y muestra el resultado.

Uso, desde webPruebas/ y con MySQL del laboratorio en marcha:
    python comparar_versiones.py
"""
import logging
import sys

from app import create_app
from consultas import CASOS, VERSIONES


def resumir(resultado):
    if resultado.get("estado_http") == 503:
        return "Base de datos no disponible"
    texto = resultado["mensaje"]
    if resultado["filas"]:
        muestra = ", ".join(" | ".join(str(v) for v in fila) for fila in resultado["filas"][:3])
        texto += f" Ej.: {muestra}" + (" ..." if len(resultado["filas"]) > 3 else "")
    return f"{texto} ({resultado['tiempo_ms']:.0f} ms)"


def main():
    app = create_app({"TESTING": True, "SQLI_VERSION": "ambas"})
    app.logger.setLevel(logging.ERROR)
    cliente = app.test_client()
    if cliente.get("/api/estado").status_code != 200:
        print("MySQL no está disponible. Ejecuta antes: docker compose up -d --wait", file=sys.stderr)
        return 1
    for caso, ficha in CASOS.items():
        entrada = ficha["prueba"]["entrada"]
        print(f"\n=== {ficha['nombre']} ({caso})\nEntrada: {entrada!r}")
        for version in VERSIONES:
            resultado = cliente.post("/api/ejecutar", json={
                "caso": caso, "version": version, "entrada": entrada}).get_json()
            print(f"  {version:<12} {resumir(resultado)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
