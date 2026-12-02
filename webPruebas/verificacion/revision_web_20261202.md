# Revisión de webPruebas — 2 de diciembre de 2026

## Implementado

Se revisó la copia local cuyo remoto es `https://github.com/lucaslv96/Laboratorio-SQLi.git`. Ya había cambios locales anteriores, incluido un experimento fuera de banda. Se conservó una copia previa de los archivos web en `/tmp/webpruebas-previo-94kzbo1x` para distinguir esta intervención del estado inicial. No se crearon commits ni se publicaron cambios.

| Archivo modificado o añadido en esta revisión | Función |
| --- | --- |
| `app.py` | Rutas GET/POST `/consultas/<version>/<caso>`, validación del campo `entrada`, lógica común con `/api/ejecutar`, fecha UTC, entrada exacta y estado HTTP en las respuestas. La URL antigua del receptor devuelve 410 sin comunicaciones. |
| `templates/index.html` | Formularios con action, method y name, enlaces de versión sin JavaScript, resultados HTML y metadatos de la ejecución, botones de exportación. |
| `static/app.js` | Actualización del action al seleccionar versión, medición visible, historial de respuestas independientes de la entrada/versión actual y descarga local. |
| `static/exportacion.js` (nuevo) | Serialización JSON y CSV sin peticiones ni ejecución SQL. |
| `static/style.css` | Presentación del área de exportación y medición, retirada de estilos del receptor. |
| `consultas/__init__.py` | Informes identificados como consulta en banda; las cuatro técnicas principales conservan sus ejemplos manuales. |
| `compose.yaml` | Imagen estándar MySQL 8.4, sin receptor, puerto de callbacks, construcción de UDF ni montaje del registro de funciones. Conserva nombre de proyecto, volumen, puerto MySQL y restricciones. |
| `iniciar_laboratorio.sh` | Arranca y espera solo a MySQL, sin borrar datos ni aplicar scripts al volumen existente. El archivo ya existía localmente sin seguimiento Git. |
| `tests/test_aplicacion.py` | Rutas y formularios, metadatos, validación, canales de error, escape HTML y retirada del receptor. |
| `tests/test_integracion.py` | Solo consultas normales de datos ficticios, formularios, permisos y configuración. Se retiran todas las demostraciones automáticas de inyección. |
| `tests/test_exportacion.js` (nuevo) | JSON/CSV con caracteres especiales, instantáneas de respuestas, estado 503 y ausencia de nuevas peticiones al exportar. Usa dobles de DOM y HTTP. |
| `README.md` y `../README.md` | Arranque, uso, rutas, exportación, alcance en banda y separación entre ejecución y validación. |
| `verificacion/http_normal_20261202.json` (nuevo) | Evidencia de HTTP real, versión de MySQL, configuración y permisos leídos. |
| `verificacion/revision_web_20261202.md` (este archivo) | Registro y limitaciones de esta revisión. |

Las diez plantillas `consultas/*/*.sql` son idénticas byte a byte a las encontradas al inicio. Se conserva la ejecución SQL real y el cursor preparado de las consultas corregidas. UNION devuelve filas; booleana y temporal ocultan filas y columnas; temporal mantiene el mensaje genérico. Solo errores/vulnerables revela errores de consulta del gestor; los fallos de conexión son 503 sin detalle privado.

No se modificaron `database/conexion.py`, los scripts de datos/inicialización ni las dependencias. `database/datos.sql` ya aparecía modificado en Git antes de esta revisión. Los archivos previos `fuera_banda/` y `database/fuera_banda.sql` se conservaron intactos y quedaron desconectados de la aplicación y del arranque. No se eliminaron contenedores huérfanos ni registros de funciones del volumen previo. No se añadieron receptores, escáneres ni clientes de explotación.

Se compararon SHA-256 antes y después de 16 archivos del experimento ML: notebook, lanzador, dependencias, datos y resultados. Todos permanecen intactos. Las evidencias históricas también se conservaron.

## Ejecutado y validado

Comandos de pruebas desde `webPruebas/`, salvo indicación distinta:

| Comprobación ejecutada | Resultado real |
| --- | --- |
| Antes de cambiar código: `env -u SQLI_INTEGRACION .venv/bin/python -B -m unittest discover -s tests -v` | 16 unitarias superadas, 10 integraciones omitidas. No se ejecutó la batería antigua de inyección. |
| Tras los cambios: el mismo comando | 21 unitarias superadas, 6 integraciones omitidas; 27 descubiertas. |
| `SQLI_INTEGRACION=1 .venv/bin/python -B -m unittest discover -s tests -p test_integracion.py -v` | 6 pruebas de integración superadas, sin omisiones ni demostraciones SQLi. |
| `node tests/test_exportacion.js` | 4 pruebas superadas. Son pruebas con dobles, no con navegador real. |
| `node --check static/app.js` y `node --check static/exportacion.js` | Sintaxis correcta. Node.js 24.22.3. |
| `bash -n iniciar_laboratorio.sh` | Sintaxis correcta. |
| `docker compose config --quiet` | Configuración válida. |
| `docker compose -f webPruebas/compose.yaml up -d --wait mysql`, desde la raíz | MySQL recreado con la imagen estándar y saludable, reutilizando el volumen existente. El receptor anterior permanece como contenedor huérfano sin iniciarse. No se borraron volúmenes ni datos. |
| `.venv/bin/python -B verificar_entorno.py --base-datos` | Código 0. Python 3.14.10; Flask 3.1.3 y mysql-connector-python 9.5.0 instalados; `pip check` correcto; estado de BD HTTP 200. No fue necesaria instalación de dependencias. |
| Servidor WSGI temporal en loopback y cliente HTTP real, ambos cerrados al terminar | 25 respuestas HTTP 200: página, tres recursos estáticos, estado, diez POST de formulario y diez POST JSON, con entradas normales. Se compararon los resultados de ambas vías. |
| Lectura de `VERSION()`, configuración y `SHOW GRANTS FOR CURRENT_USER()` | MySQL **8.4.13**, `local_infile=0`, `secure_file_priv="NULL"`, límite de sesión 4000 ms. Cuenta conectada `sqli_lab@%`: USAGE y SELECT sobre `sqli_laboratorio.*`. |
| Compilación en memoria con `ast.parse` de 11 archivos Python web, excluyendo entorno y configuración privada | Sin errores de sintaxis. |
| `git diff --check`, desde la raíz | Sin errores de espacios. |
| Comparación contra la copia previa | 10 plantillas SQL y 16 archivos ML sin cambios. |

La evidencia HTTP está en [http_normal_20261202.json](http_normal_20261202.json). Se verificaron los datos esperados: diez productos, diez usuarios y seis informes; producto 1, categoría perifericos, informe 1, usuario existente/inexistente, correos normales y búsquedas sin coincidencias. La integración también comprobó `O'Reilly` como texto literal exclusivamente en la consulta corregida.

El entorno restringido bloqueó inicialmente Docker y TCP local; las comprobaciones reales se ejecutaron después con los permisos concedidos. La primera ejecución de las seis integraciones pasó cinco y falló la aserción que esperaba `None` en `secure_file_priv`: este servidor devuelve el texto especial `"NULL"`. Se ajustó la comprobación a ambas representaciones y la ejecución final pasó las seis. No se modificó la restricción del servidor para conseguir ese resultado.

Los controles del conector para deshabilitar sentencias apiladas y archivos se validaron mediante sus pruebas unitarias y lectura de configuración. No se ejecutaron sentencias apiladas, comandos de archivos, escrituras, callbacks ni payloads de inyección contra MySQL.

## Pendiente de comprobación manual

- Interacción en un navegador real: selector, sugerencias, presentación y descarga de JSON/CSV. La serialización y el flujo de descarga se probaron con dobles; las respuestas HTML y JSON se comprobaron por HTTP real.
- Las cuatro demostraciones de inyección y su comparación con las versiones corregidas, incluida la observación de retardos. Quedan para el usuario; no se afirma que estas técnicas estén validadas por las consultas normales.
- Inicialización de una base completamente vacía e instalación limpia en otro equipo. Se revisaron los scripts, pero el arranque probado reutilizó los datos existentes.
- El rechazo efectivo por MySQL de sentencias apiladas y operaciones de archivos no se ensayó en esta sesión; se conservaron las restricciones y se comprobaron permisos/opciones sin intentar esas operaciones.

Fuera de banda queda fuera del alcance práctico. No hay una prueba de esa técnica en esta entrega. MySQL queda en ejecución; el servidor HTTP temporal de comprobación terminó. Para abrir la interfaz, ejecutar `.venv/bin/python app.py` desde `webPruebas/`.
