# Verificación de la revisión del repositorio

Revisión realizada el **1 de diciembre de 2026**. Las evidencias previas de `webPruebas/verificacion/` se conservan sin cambios; este registro describe las comprobaciones de la revisión de organización y documentación.

## Cambios y conservación

- Se añade un README general y se actualiza la guía detallada de la web.
- Las dependencias web siguen en `webPruebas/requirements.txt`: Flask 3.1.3 y mysql-connector-python 9.5.0. Son las dos dependencias externas directas que importa ese componente. Las pruebas utilizan `unittest`, de la biblioteca estándar.
- Se compararon SHA-256 con un inventario anterior a los cambios: se conservan sin alteración las evidencias anteriores y el código de la web.

## Pruebas ejecutadas

| Comprobación | Resultado |
| --- | --- |
| Desde `webPruebas/`: `.venv/bin/python -m unittest discover -s tests -v` | 16 pruebas superadas y 10 de integración omitidas por defecto |
| `node --check webPruebas/static/app.js` | Correcto con Node.js 24.22.3 |
| `docker compose -f webPruebas/compose.yaml config --quiet` | Correcto con Docker 29.9.3 y Compose 5.7.1 |
| Compilación en memoria de los archivos Python | Sin errores de sintaxis |
| Cliente de pruebas Flask, sin sustituir el conector | Página y dos recursos estáticos: 200. Estado de BD y diez combinaciones de formulario/versión: 503 por falta del conector |
| `webPruebas/.venv/bin/python webPruebas/verificar_entorno.py --base-datos` | Código 1: Flask disponible; falta mysql-connector-python y la base no está disponible |
| Desde `webPruebas/`: `SQLI_INTEGRACION=1 .venv/bin/python -m unittest discover -s tests -p test_integracion.py -v` | Falla la preparación por base inaccesible: 0 pruebas de integración ejecutadas |
| Arranque mediante `.venv/bin/python app.py` desde `webPruebas/` | Importa Flask y crea la aplicación; la sesión impide crear el socket (`PermissionError: Operation not permitted`) |
| `docker compose -f webPruebas/compose.yaml ps` | Acceso al servicio Docker denegado |
| Creación de entornos virtuales temporales | Comprobada con Python 3.14.10; no se distribuyen entornos virtuales |
| Instalación de requisitos mediante pip | No completada: no se obtienen distribuciones del conector MySQL desde esta sesión |

`pip check` no detecta conflictos entre los paquetes ya instalados de la web, pero **eso no acredita que estén todos los requisitos**. No se ha podido validar una instalación limpia completa. Las pruebas unitarias con dobles del conector no demuestran ejecución SQL. El cliente de pruebas Flask tampoco acredita acceso HTTP por socket ni interacción con un navegador.

## Exclusiones y revisión de archivos sensibles

Se verificaron las reglas de `.gitignore` con `git check-ignore --no-index` y metadatos Git temporales fuera del proyecto. Se comprobó que excluyen entornos, cachés, configuración local, claves privadas, registros locales y rutas de datos de MySQL, y que conservan los ejemplos de configuración, los tres scripts SQL y los registros de evidencias.

La revisión del código, los archivos de configuración y las evidencias accesibles encontró contraseñas ficticias del laboratorio y valores de prueba. La búsqueda de patrones de claves privadas y tokens habituales no encontró coincidencias. Se inspeccionaron también las entradas de la copia ZIP previa, que se conserva intacta.

**No se ha podido auditar el índice ni el historial de Git**: `.git/` está vacía en esta sesión y `git status` indica que no es un repositorio. Por tanto, no se puede afirmar qué archivos están ya versionados ni desversionarlos. El `.gitignore` no deja de versionar archivos que ya estén en un índice real. Al disponer de la copia Git completa, se puede comprobar sin modificarla con:

```bash
git status --short
git ls-files -ci --exclude-standard
```

Si el segundo comando muestra archivos, deben revisarse antes de retirarlos del índice. No se ha creado un repositorio Git en el proyecto, un commit ni una publicación, ni se ha reescrito ningún historial.

## Pendiente de validar

La inicialización, restauración y ejecución SQL en MySQL real, la integración completa y la interacción en un navegador requieren otra sesión que permita esos servicios. El canal fuera de banda sigue pendiente de implementación; la consulta de informes no lo demuestra.
