"""Comprueba requisitos exactos y, opcionalmente, las tablas de MySQL."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
import subprocess
import sys

BASE = Path(__file__).resolve().parent


def comprobar(comprobar_bd=False):
    requisitos = []
    for linea in (BASE / "requirements.txt").read_text().splitlines():
        if not linea.strip() or linea.startswith("#"):
            continue
        nombre, esperada = linea.split("==")
        try:
            instalada = version(nombre)
        except PackageNotFoundError:
            instalada = None
        requisitos.append({"paquete": nombre, "requerida": esperada,
                           "instalada": instalada, "correcta": instalada == esperada})
    pip = subprocess.run([sys.executable, "-m", "pip", "--disable-pip-version-check",
                          "check"], text=True, capture_output=True, timeout=30)
    informe = {
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "interprete": sys.executable,
        "entorno_virtual": sys.prefix != sys.base_prefix,
        "requisitos": requisitos,
        "pip_check": {"correcto": pip.returncode == 0, "salida": pip.stdout.strip(),
                      "stderr": pip.stderr.strip()},
        "base_datos": {"comprobada": False},
    }
    correcto = all(r["correcta"] for r in requisitos) and pip.returncode == 0
    if comprobar_bd:
        try:
            from app import create_app
            respuesta = create_app().test_client().get("/api/estado")
            informe["base_datos"] = {"comprobada": True, "http": respuesta.status_code,
                                     **respuesta.get_json()}
            correcto = correcto and respuesta.status_code == 200
        except ImportError as error:
            informe["base_datos"] = {"comprobada": True, "disponible": False,
                                     "mensaje": str(error)}
            correcto = False
    informe["correcto"] = correcto
    return informe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-datos", action="store_true")
    parser.add_argument("--salida", type=Path, help="Guardar también el resultado en JSON.")
    args = parser.parse_args()
    informe = comprobar(args.base_datos)
    contenido = json.dumps(informe, ensure_ascii=False, indent=2)
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(contenido + "\n", encoding="utf-8")
    print(contenido)
    return 0 if informe["correcto"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
