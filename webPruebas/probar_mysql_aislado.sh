#!/usr/bin/env bash
# Operaciones normales y demostraciones de inyección (vulnerable frente a corregida).
# El proyecto y el volumen se crean para esta ejecución y se eliminan al terminar.
set -euo pipefail
cd -- "$(dirname -- "$0")"
python_pruebas="${SQLI_TEST_PYTHON:-.venv/bin/python}"
puerto="${SQLI_TEST_DB_PORT:-13307}"
if [[ ! "$puerto" =~ ^[0-9]{1,5}$ ]] || (( 10#$puerto < 1 || 10#$puerto > 65535 )); then
    printf '%s\n' 'SQLI_TEST_DB_PORT debe estar entre 1 y 65535.' >&2
    exit 1
fi
proyecto="$("$python_pruebas" -c 'import uuid; print("webpruebas-test-" + uuid.uuid4().hex)')"
compose_pruebas() {
    DB_PORT="$puerto" docker compose -f compose.yaml -p "$proyecto" "$@"
}
limpiar() {
    resultado=$?
    trap - EXIT
    if (( resultado != 0 )); then compose_pruebas logs --no-color mysql || true; fi
    # -p identifica únicamente los recursos nuevos de esta ejecución.
    if ! compose_pruebas down --volumes; then
        printf 'No se pudo limpiar el proyecto de pruebas %s.\n' "$proyecto" >&2
        if (( resultado == 0 )); then resultado=1; fi
    fi
    exit "$resultado"
}
compose_pruebas config --quiet
printf 'Proyecto aislado: %s; MySQL en 127.0.0.1:%s\n' "$proyecto" "$puerto"
trap limpiar EXIT
compose_pruebas up -d --wait --wait-timeout 180 mysql
SQLI_INTEGRACION=1 SQLI_TEST_DB_PORT="$puerto" "$python_pruebas" -B -m unittest discover -s tests -p test_integracion.py -v
if [[ -n "${SQLI_INFORME_DIR:-}" ]]; then
    # Informes HTML (requiere requirements-dev.txt): matriz de ataques y detalle de pytest.
    SQLI_INTEGRACION=1 SQLI_TEST_DB_PORT="$puerto" "$python_pruebas" -B -m pytest -v \
        tests/test_inyeccion.py tests/test_catalogo_ataques.py \
        --informe-ataques="$SQLI_INFORME_DIR/ataques.html" \
        --html="$SQLI_INFORME_DIR/pruebas.html" --self-contained-html
else
    SQLI_INTEGRACION=1 SQLI_TEST_DB_PORT="$puerto" "$python_pruebas" -B -m unittest discover -s tests -p test_inyeccion.py -v
    SQLI_INTEGRACION=1 SQLI_TEST_DB_PORT="$puerto" "$python_pruebas" -B -m unittest discover -s tests -p test_catalogo_ataques.py -v
fi
# Comprobar también que repetir los datos de ejemplo no duplica las filas.
compose_pruebas exec -T mysql mysql --protocol=socket -uroot '-pRootSoloLaboratorio_2026!' < database/datos.sql
SQLI_INTEGRACION=1 SQLI_TEST_DB_PORT="$puerto" "$python_pruebas" -B -m unittest discover -s tests -p test_integracion.py -k test_01_datos_iniciales -v
