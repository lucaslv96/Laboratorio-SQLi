"""Ejecuta las celdas del notebook en orden, sin modificarlo ni requerir Jupyter."""
import json
import os
from pathlib import Path


def main():
    base = Path(__file__).resolve().parent
    os.chdir(base)
    # Las figuras se guardan en archivos; el lanzador no abre ventanas.
    os.environ["MPLBACKEND"] = "Agg"
    notebook = json.loads((base / "sqliML.ipynb").read_text(encoding="utf-8"))
    contexto = {"__name__": "__main__"}
    for numero, celda in enumerate(notebook["cells"], start=1):
        if celda["cell_type"] == "code":
            print(f"Ejecutando celda {numero}...", flush=True)
            codigo = "".join(celda["source"])
            exec(compile(codigo, f"sqliML.ipynb:celda_{numero}", "exec"), contexto)
    print(f"Resultados: {contexto['RESULTADOS']}", flush=True)


if __name__ == "__main__":
    main()
