"""Informes de pytest para el laboratorio.

    SQLI_INTEGRACION=1 python -m pytest --informe-ataques=informe/ataques.html \
        --html=informe/pruebas.html --self-contained-html

- ``--informe-ataques``: matriz visual ataque × versión (vulnerable en rojo si cae,
  corregida en verde si resiste) y la lista del resto de pruebas. No requiere plugins.
- ``--html`` (pytest-html, opcional): informe detallado con dos columnas añadidas,
  qué comprueba cada prueba y el efecto observado en MySQL.
"""
from datetime import datetime
from html import escape
from pathlib import Path
import platform

import pytest

_resultados = {}  # nodeid -> resultado (las subpruebas se agrupan en su prueba)


def pytest_addoption(parser):
    parser.addoption("--informe-ataques", metavar="RUTA",
                     help="genera una matriz HTML de los ataques: vulnerable frente a corregida")


@pytest.hookimpl(optionalhook=True)
def pytest_html_report_title(report):
    report.title = "Laboratorio SQLi · Pruebas de inyección antes y después de corregir"


@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_header(cells):
    cells.insert(2, "<th>Qué comprueba</th>")
    cells.insert(3, "<th>Efecto observado</th>")


@pytest.hookimpl(optionalhook=True)
def pytest_html_results_table_row(report, cells):
    cells.insert(2, f"<td>{escape(getattr(report, 'descripcion', ''))}</td>")
    cells.insert(3, f"<td>{escape(getattr(report, 'observado', ''))}</td>")


@pytest.hookimpl(optionalhook=True)
def pytest_metadata(metadata):
    for clave in ("JAVA_HOME", "Plugins"):
        metadata.pop(clave, None)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    resultado = yield
    report = resultado.get_result()
    doc = (getattr(item.obj, "__doc__", None) or "").strip()
    report.descripcion = doc.splitlines()[0] if doc else ""
    report.observado = getattr(item.module, "OBSERVADO", {}).get(item.name, "")
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        previo = _resultados.get(item.nodeid)
        if previo is None:
            _resultados[item.nodeid] = {
                "modulo": item.module.__name__, "nombre": item.name, "estado": report.outcome,
                "descripcion": report.descripcion, "observado": report.observado,
                "ms": report.duration * 1000,
            }
        else:
            previo["ms"] = max(previo["ms"], report.duration * 1000)
            if report.outcome == "failed":
                previo["estado"] = "failed"


def pytest_sessionfinish(session):
    ruta = session.config.getoption("--informe-ataques")
    if ruta:
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        Path(ruta).write_text(_informe(), encoding="utf-8")


def _informe():
    from ataques import ATAQUES

    resultados = list(_resultados.values())
    por_nombre = {r["nombre"]: r for r in resultados if r["modulo"] == "test_catalogo_ataques"}
    filas = []
    for ataque in ATAQUES:
        celdas = []
        for version, sufijo in (("vulnerables", "vulnerable"), ("corregidas", "corregida")):
            r = por_nombre.get(f"test_{ataque.id.replace('-', '_')}__{sufijo}")
            if r is None:
                celdas.append('<td class="sin">No ejecutada</td>')
                continue
            if version == "vulnerables":
                clase, etiqueta = (("cae", "✗ Comprometida") if ataque.esperado_vulnerable
                                   else ("parcial", "! Falla por defensa en profundidad"))
            else:
                clase, etiqueta = "resiste", "✓ Resiste"
            if r["estado"] != "passed":
                clase, etiqueta = "fallo", "Prueba fallida: comportamiento inesperado"
            celdas.append(f'<td class="{clase}"><strong>{etiqueta}</strong>'
                          f'<small>{escape(r["observado"])}</small></td>')
        filas.append(f"<tr><th scope=row>{escape(ataque.titulo)}<small>{escape(ataque.tecnica)}</small>"
                     f"<code>{escape(ataque.entrada)}</code></th>{''.join(celdas)}</tr>")

    otras = [r for r in resultados if r["modulo"] != "test_catalogo_ataques"]
    lista = "".join(
        f'<tr class="{r["estado"]}"><td>{"✓" if r["estado"] == "passed" else "–" if r["estado"] == "skipped" else "✗"}</td>'
        f'<td>{escape(r["modulo"])}</td><td>{escape(r["descripcion"] or r["nombre"])}</td>'
        f'<td>{r["ms"]:.0f} ms</td></tr>' for r in otras)
    total = len(resultados)
    ok = sum(r["estado"] == "passed" for r in resultados)
    saltadas = sum(r["estado"] == "skipped" for r in resultados)
    fallidas = total - ok - saltadas
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe de ataques · Laboratorio SQLi</title>
<style>
:root {{ font-family: system-ui, sans-serif; color: #152233; background: #eef2f7; }}
body {{ margin: 0; }} header {{ background: linear-gradient(120deg, #152233, #1f4e79); color: white; padding: 1.5rem 2rem; }}
h1 {{ margin: 0 0 .3rem; }} header p {{ margin: 0; opacity: .85; }}
main {{ max-width: 1200px; margin: auto; padding: 1.5rem 1rem 3rem; }}
.cifras {{ display: flex; gap: 1rem; flex-wrap: wrap; margin-bottom: 1.5rem; }}
.cifra {{ background: white; border: 1px solid #d3dce6; border-radius: .6rem; padding: .8rem 1.2rem; min-width: 9rem; }}
.cifra b {{ display: block; font-size: 1.8rem; }} .cifra.ok b {{ color: #1b6b3a; }} .cifra.ko b {{ color: #b3261e; }}
table {{ width: 100%; border-collapse: separate; border-spacing: 0 .4rem; }}
th, td {{ text-align: left; vertical-align: top; padding: .7rem .9rem; background: white; }}
thead th {{ background: none; color: #4a5d72; font-size: .8rem; text-transform: uppercase; letter-spacing: .05em; }}
tbody th {{ border-radius: .5rem 0 0 .5rem; width: 36%; }} tbody td {{ width: 32%; }} .otras td {{ width: auto; }} tbody td:last-child {{ border-radius: 0 .5rem .5rem 0; }}
small {{ display: block; color: #4a5d72; font-weight: normal; margin-top: .15rem; overflow-wrap: anywhere; }}
code {{ display: block; margin-top: .35rem; font-size: .8rem; background: #f1f4f8; padding: .25rem .4rem; border-radius: .3rem; overflow-wrap: anywhere; font-weight: normal; }}
td.cae {{ background: #fdecea; border-left: 5px solid #b3261e; }} td.cae strong {{ color: #b3261e; }}
td.resiste {{ background: #e3f4e9; border-left: 5px solid #1b6b3a; }} td.resiste strong {{ color: #1b6b3a; }}
td.parcial {{ background: #fff2d9; border-left: 5px solid #8a5300; }} td.parcial strong {{ color: #8a5300; }}
td.fallo {{ background: #b3261e; color: white; }} td.fallo small {{ color: white; }}
h2 {{ margin-top: 2rem; }} .otras td {{ padding: .4rem .7rem; }} .otras tr.failed td {{ background: #fdecea; }}
.otras tr.skipped td {{ color: #8796a8; }} .nota {{ color: #4a5d72; font-size: .9rem; }}
</style></head><body>
<header><h1>Inyección SQL: vulnerable frente a corregida</h1>
<p>Informe generado por pytest el {fecha} · Python {platform.python_version()} · MySQL 8.4 real</p></header>
<main>
<div class="cifras">
<div class="cifra"><b>{len(ATAQUES)}</b>ataques</div>
<div class="cifra ok"><b>{ok}</b>pruebas superadas</div>
<div class="cifra{' ko' if fallidas else ''}"><b>{fallidas}</b>pruebas fallidas</div>
<div class="cifra"><b>{saltadas}</b>omitidas</div>
</div>
<p class="nota">Cada ataque se envía con la misma entrada a las dos versiones. En rojo, la consulta concatenada se ve alterada; en verde, la consulta preparada trata la entrada como un dato. Una celda roja sólida indicaría que la prueba ha fallado.</p>
<table><thead><tr><th>Ataque</th><th>Versión vulnerable</th><th>Versión corregida</th></tr></thead>
<tbody>{''.join(filas)}</tbody></table>
<h2>Resto de pruebas</h2>
<table class="otras"><thead><tr><th></th><th>Módulo</th><th>Qué comprueba</th><th>Tiempo</th></tr></thead>
<tbody>{lista}</tbody></table>
</main></body></html>
"""
