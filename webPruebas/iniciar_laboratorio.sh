#!/usr/bin/env bash
# Arranque local sin eliminar volúmenes ni reaplicar scripts a datos existentes.
set -eu
cd -- "$(dirname -- "$0")"
docker compose up -d --wait mysql
printf '%s\n' 'MySQL preparado. Inicia Flask con python app.py (FLASK_PORT=5000 por defecto).'
