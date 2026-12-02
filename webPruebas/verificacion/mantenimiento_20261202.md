# Mantenimiento de webPruebas — 2 de diciembre de 2026

## Alcance e implementación

La copia local tiene como remoto `https://github.com/lucaslv96/Laboratorio-SQLi.git`. Se buscaron instrucciones `AGENTS.md` en el repositorio y sus directorios superiores; no se encontraron. Se leyeron los README y la configuración actual. El árbol de trabajo estaba limpio al comenzar. No se hicieron commits ni publicaciones.

Se añadió `SQLI_VERSION=ambas|vulnerables|corregidas`. La versión habilitada determina las opciones del selector, enlaces, acciones de formularios, plantillas enviadas al navegador y rutas GET/POST y API. Las peticiones directas a una versión deshabilitada devuelven 404 antes de ejecutar SQL. Una selección anterior en sessionStorage solo se recupera si sigue habilitada. El modo predeterminado conserva ambas versiones y las URL existentes.

`FLASK_PORT`, predeterminado 5000, configura `python app.py`, que sigue escuchando solo en `127.0.0.1`, sin depurador. Los puertos de Flask y MySQL se validan después de cargar entorno, archivo local y configuración de pruebas. Un modo o puerto inválido impide el arranque. `config_local.py` conserva su prioridad sobre el entorno. Compose admite `DB_PORT` para elegir el puerto publicado de MySQL, con 3307 como valor predeterminado.

Los errores HTTP de `/api/` se serializan como JSON; se conservan el código HTTP y las cabeceras, incluido `Allow` en 405. Los errores SQL mantienen los canales didácticos y la compatibilidad anterior: solo errores/vulnerables muestra el detalle del gestor, los casos ciegos mantienen su mensaje y las conexiones fallidas devuelven 503 sin detalles privados.

Las cinco consultas corregidas ya usaban `cursor(prepared=True)` y `cursor.execute(plantilla, (entrada,))`. Se conservaron y se comprobaron con dobles del cursor y con MySQL real. Las plantillas SQL, conexión, scripts de inicialización y datos no necesitaron cambios. La exportación conserva una copia de la respuesta recibida, incluido su `estado_http`, sin sobrescribirlo ni repetir SQL. Se ampliaron las pruebas del historial, CSV y JSON.

`probar_mysql_aislado.sh` crea un proyecto Compose aleatorio con un volumen nuevo, ejecuta las integraciones y recarga `datos.sql` solo en esa instancia para comprobar que no duplica filas. Al salir elimina exclusivamente los recursos recién creados. Las credenciales y el puerto de la integración aislada prevalecen sobre cualquier configuración local de la aplicación.

No se modificaron el experimento ML, sus datos ni resultados. `git diff --exit-code HEAD -- sqliML.ipynb ejecutar_ml.py requirements-ml.txt data results` terminó con código 0. No se ejecutó el experimento. Las plantillas vulnerables y los archivos previos fuera de banda permanecen intactos y no se activaron sus servicios. No se ejecutaron escáneres ni demostraciones de explotación.

## Comprobaciones ejecutadas

| Comprobación | Resultado y alcance |
| --- | --- |
| `env -u SQLI_INTEGRACION .venv/bin/python -B -m unittest discover -s tests -v` | 34 descubiertas: **26 superadas con dobles y 8 integraciones omitidas**. Configuración y prioridad, selección de versión, rutas, API, formularios URL-encoded y multipart, límites 0/2000/2001 caracteres, metadatos, escape, canales de error, separación de parámetros y cierre de conexión. |
| `node tests/test_exportacion.js` | **7 pruebas superadas con dobles de DOM y HTTP**. JSON conserva valores y tipos; el CSV se analiza de nuevo y se compara campo a campo, incluidas filas, decimales como texto, null, Unicode, comillas, comas y saltos de línea. Cambiar versión/entrada o descargar repetidamente no altera ni reejecuta las respuestas guardadas. Se comprueba también una selección de sesión deshabilitada. |
| `bash probar_mysql_aislado.sh` | Código 0. **8 integraciones superadas con MySQL real**, sin omisiones; después **1 comprobación adicional de recarga superada**. Inicialización automática desde volumen vacío, 10 productos/10 usuarios/6 informes, operaciones normales en ambas versiones, modos individuales, formularios y JSON, valores literales en los cinco casos corregidos, permisos y configuración de MySQL. |
| `node --check static/app.js` y `node --check static/exportacion.js` | Sintaxis correcta. |
| `bash -n iniciar_laboratorio.sh probar_mysql_aislado.sh` | Sintaxis correcta. |
| `docker compose -f webPruebas/compose.yaml config --quiet`, desde la raíz | Configuración válida. |
| `.venv/bin/python -B verificar_entorno.py` | Código 0: Python 3.14.10, Flask 3.1.3, mysql-connector-python 9.5.0 y `pip check` correcto. Este comando se ejecutó sin `--base-datos`; la ejecución real de SQL corresponde a la prueba aislada anterior. |
| Arranque real de `python app.py` en los tres modos y puertos temporales de loopback, mediante `/tmp/webpruebas_mantenimiento_http.py` | **75 respuestas HTTP reales comprobadas** con cliente urllib. Página, rutas por versión/caso, API y errores 400/404/405/413. La BD se mantuvo deliberadamente inaccesible en esta comprobación: la versión habilitada responde 503 y la deshabilitada 404. Esto verifica el arranque, puerto y transporte HTTP; no se presenta como validación SQL. Los tres procesos Flask se cerraron al terminar. |
| `docker volume ls --format '{{.Name}}'`, antes y después | Antes: `dvwa_dvwa`, `webpruebas-sqli_mysql_datos`. Después: los mismos dos volúmenes. El volumen de pruebas se creó y eliminó en su proyecto independiente. Los volúmenes anteriores no se montaron ni se modificaron mediante la prueba. |
| `git diff --check` | Sin errores de espacios. |

Proyecto utilizado en la integración: `webpruebas-test-8f5e5be5359a45f2ac64b56ce3fb91f2`. MySQL se publicó en `127.0.0.1:13307`. La integración verificó la rama 8.4, `local_infile=0`, `secure_file_priv` deshabilitado, límite de sesión de 4000 ms y una cuenta con SELECT sin escritura, FILE ni EXECUTE. No se probaron esos privilegios intentando operaciones prohibidas.

El entorno restringido denegó inicialmente el socket de Docker y la creación de sockets TCP. Las comprobaciones correspondientes se repitieron con los permisos concedidos y finalizaron correctamente. La denegación inicial no se contó como validación. Al terminar no quedó ningún servicio de pruebas en ejecución.

Evidencias conservadas:

- [unitarias_mantenimiento_20261202.log](unitarias_mantenimiento_20261202.log)
- [javascript_mantenimiento_20261202.log](javascript_mantenimiento_20261202.log)
- [mysql_aislado_mantenimiento_20261202.log](mysql_aislado_mantenimiento_20261202.log)
- [http_arranque_mantenimiento_20261202.json](http_arranque_mantenimiento_20261202.json)

## Archivos de esta intervención

- `app.py`: configuración, validación y errores HTTP de API; control de versiones en servidor.
- `templates/index.html`: opciones, enlaces y plantillas limitados a las versiones habilitadas; SQL visible también sin JavaScript.
- `static/app.js`: conservar exactamente la respuesta en el historial exportable.
- `config_local.example.py`: ejemplo del modo y puerto HTTP.
- `compose.yaml`: puerto MySQL configurable.
- `iniciar_laboratorio.sh`: mensaje de arranque compatible con el puerto HTTP configurable.
- `probar_mysql_aislado.sh` (nuevo): instancia de pruebas independiente y limpieza de sus propios recursos.
- `tests/test_aplicacion.py`: validación, multipart, errores HTTP y contrato del cursor preparado.
- `tests/test_configuracion.py` (nuevo): tres modos, rechazo antes de ejecutar SQL y prioridad de configuración.
- `tests/test_integracion.py`: valores literales y selección de versión con MySQL; configuración explícita de la instancia aislada.
- `tests/test_exportacion.js`: recuperación exacta de CSV/JSON, historial múltiple y sesión antigua.
- `README.md` y `../README.md`: instalación, arranque, configuración, pruebas y límites actuales.
- Este registro y los cuatro archivos de evidencia enlazados arriba (nuevos). Las evidencias anteriores se conservaron.

## Pendientes reales y límites

- Interacción y descarga en un navegador real. Los flujos JavaScript se probaron con dobles; urllib y el cliente Flask no ejecutan JavaScript.
- Instalación limpia de dependencias en otro equipo. Se reutilizó el entorno Python existente y la imagen MySQL disponible; la base de pruebas sí se inicializó desde cero.
- Las demostraciones manuales de inyección no se ejecutaron y no se declaran validadas por las operaciones normales. Se conservan para el uso didáctico ya existente.
- El historial solo persiste mientras permanece abierta la página. El CSV representa los campos compuestos como JSON dentro de celdas; JSON conserva directamente los tipos de la respuesta.

La exportación requiere JavaScript. No se ampliaron capacidades de extracción mediante errores, comunicaciones fuera de banda, funciones MySQL personalizadas ni automatización de explotación. Flask conserva su servidor de desarrollo para uso local.
