#!/usr/bin/env bash
# Arranque local sin eliminar volúmenes ni reaplicar scripts a datos existentes.
set -eu
cd -- "$(dirname -- "$0")"
docker compose up -d --wait mysql
printf '%s\n' 'MySQL preparado. Inicia Flask y abre http://127.0.0.1:5000.'
