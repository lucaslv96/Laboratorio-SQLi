# webPruebas: laboratorio local de inyección SQL

Aplicación universitaria propia de Hacking Ético, con Flask, MySQL 8.4 y datos ficticios. Conserva consultas deliberadamente vulnerables y consultas corregidas con parámetros reales. El experimento de aprendizaje automático es independiente y no interviene en la web.

## Instalación y arranque

Desde `Code/`:

```bash
cd webPruebas
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python verificar_entorno.py
docker compose config --quiet
bash iniciar_laboratorio.sh
python verificar_entorno.py --base-datos
python app.py
```

Si ya existe `.venv`, se puede reutilizar. Abre **http://127.0.0.1:5000**. Flask escucha solo en loopback y sin depurador. Compose utiliza la imagen estándar `mysql:8.4`, publica únicamente `127.0.0.1:3307` y conserva el volumen `webpruebas-sqli_mysql_datos`. El script de arranque espera a MySQL, sin borrar datos ni aplicar SQL administrativo a volúmenes existentes.

Solo un volumen vacío ejecuta, por orden, `database/inicializar.sql`, `database/datos.sql` y `database/usuario_contenedor.sql`. Crean diez productos, diez usuarios y seis informes ficticios. La inicialización desde cero se ha comprobado en un proyecto Compose independiente con un volumen nuevo. Si la base no está lista, revisa `docker compose logs mysql`; borrar el volumen no forma parte del procedimiento de arranque.

Para detener MySQL conservando datos: `docker compose down`. Detén Flask con `Ctrl+C`.

## Configuración y permisos

| Parámetro | Valor predeterminado |
| --- | --- |
| `SQLI_VERSION` | `ambas`; también admite `vulnerables` o `corregidas` |
| `FLASK_PORT` | `5000`, puerto HTTP de `python app.py` |
| `DB_HOST` | `127.0.0.1`, solo se admiten destinos locales |
| `DB_PORT` | `3307` |
| `DB_USER` | `sqli_lab` |
| `DB_PASSWORD` | `SoloLaboratorio_2026!`, ficticia |
| `DB_NAME` | `sqli_laboratorio` |
| `DB_SOCKET` | Vacío, admite socket Unix local |

Se leen las variables de entorno y después `config_local.py`, que tiene prioridad. Para adaptar la configuración: `cp config_local.example.py config_local.py`. El archivo local se excluye de Git; no se cargan archivos `.env`.

Ejemplos de arranque desde `webPruebas/`, con el entorno virtual activo:

```bash
SQLI_VERSION=vulnerables FLASK_PORT=5001 python app.py
SQLI_VERSION=corregidas FLASK_PORT=5002 python app.py
SQLI_VERSION=ambas FLASK_PORT=5000 python app.py
```

Ejecuta el comando del modo deseado. La selección se aplica al selector, enlaces, plantillas enviadas al navegador, rutas GET/POST y API. Una versión deshabilitada devuelve **404 antes de abrir la base de datos**, aunque se envíe directamente una petición o se conserve una selección antigua en el navegador. El modo predeterminado mantiene ambas versiones y las URL anteriores. Los nombres de modo son exactos; un modo desconocido o un puerto fuera de `1..65535` impide el arranque con un mensaje de configuración. Reinicia Flask después de cambiar estos valores. `FLASK_PORT` controla `python app.py`; si utilizas el CLI de Flask, configura su puerto con `flask run --port ...`.

Compose también admite `DB_PORT` para publicar MySQL en otro puerto de loopback, por ejemplo `DB_PORT=3308 docker compose up -d --wait`. Debes usar el mismo `DB_PORT` al arrancar Flask. Compose no lee `config_local.py`: este archivo configura únicamente la aplicación y puede sobrescribir sus variables de entorno. Compose sí admite su propio `.env`; ten en cuenta esa diferencia si lo creas.

La aplicación usa una cuenta con `SELECT` sobre esta base, sin permisos de escritura, `FILE` ni `EXECUTE`. Los scripts `CREATE USER IF NOT EXISTS` conservan las cuentas anteriores: una instalación previa con permisos distintos requiere revisión administrativa, no se cambian automáticamente sus permisos. La conexión mantiene `allow_local_infile=False`, desactiva `MULTI_STATEMENTS` y establece un límite de ejecución de 4000 ms. Compose deshabilita `local_infile`, MySQL X y las operaciones de archivos mediante `secure-file-priv=NULL`.

Como alternativa, con un MySQL 8.4 local ya instalado, un administrador puede ejecutar `database/inicializar.sql` seguido de `database/datos.sql`, y configurar el puerto o socket real. `usuario_contenedor.sql` solo corresponde al contenedor. No se necesita SQLite ni ninguna migración.

## Formularios, rutas y API

Elige la versión, introduce un valor y pulsa **Ejecutar**. Las tarjetas muestran resultados, fecha UTC, versión ejecutada, estado HTTP, tiempo, SQL y parámetros. Cambiar el selector no cambia una respuesta ya obtenida. Los detalles del error de MySQL solo aparecen en el caso **errores**, versión **vulnerable**; los fallos de conexión devuelven 503 sin detalles del gestor.

| Caso en la URL | Operación | Entrada normal | Respuesta normal esperada |
| --- | --- | --- | --- |
| `errores` | Producto por identificador | `1` | Teclado de laboratorio, 29.90 |
| `union` | Productos por categoría | `perifericos` | Teclado y ratón, 29.90 y 14.50 |
| `booleana` | Comprobar usuario | `ana` / `nadie` | Registrado. / No registrado., sin filas ni columnas |
| `temporal` | Comprobar correo | `ana@example.test` | Comprobación procesada., sin filas ni columnas |
| `fuera_banda` | Informes, **en banda** | `1` | Informe de inventario y resumen |

Para cada caso existen las rutas convencionales:

- `GET /consultas/vulnerables/<caso>` y `GET /consultas/corregidas/<caso>` muestran los formularios sin ejecutar consultas.
- `POST` a esas mismas rutas acepta `application/x-www-form-urlencoded` o `multipart/form-data` con un único campo **entrada** y devuelve HTML con el resultado. La versión y el caso están en la propia URL.
- Los formularios tienen `action`, `method="post"` y `name="entrada"`. Sin JavaScript se puede elegir versión con los enlaces de cada tarjeta y enviar el formulario. La descarga de resultados requiere JavaScript.

Ejemplo normal para un cliente HTTP externo, sin escáneres:

```bash
curl --data-urlencode 'entrada=perifericos' http://127.0.0.1:5000/consultas/vulnerables/union
```

Se conserva `POST /api/ejecutar` con JSON `{"caso":"union","version":"corregidas","entrada":"perifericos"}` y sus campos anteriores. Se añaden `fecha` (UTC ISO 8601), `entrada` exacta y `estado_http`. El JavaScript reutiliza esta API. `GET /api/estado` comprueba la conexión y cuenta las tres tablas. Ambas vías de ejecución comparten la misma lógica; no hay respuestas SQL simuladas ni detección por palabras clave.

La entrada debe ser texto de hasta 2000 caracteres; se conserva sin recortar espacios ni normalizarla. Se admite texto vacío como búsqueda sin coincidencias. Una entrada ausente, repetida en el formulario, de tipo incorrecto o demasiado larga devuelve 400 sin consultar MySQL. Un JSON malformado también devuelve 400; las peticiones de más de 16 KiB devuelven 413. Los errores HTTP 404, 405 y 413 de `/api/` tienen cuerpo JSON con `mensaje` y `estado_http`; se conserva la cabecera `Allow` de 405. Las rutas de formulario devuelven HTML o un mensaje de validación. Se mantiene la respuesta didáctica 200 de los errores SQL: comprueba también `error` y `mensaje`, no solo el estado HTTP. Los dos casos ciegos conservan sus mensajes y ocultan detalles SQL; un fallo de conexión devuelve 503.

La versión vulnerable incorpora la entrada en las plantillas de `consultas/vulnerables/`. La corregida entrega la plantilla intacta y `(entrada,)` a `cursor.execute()` mediante `cursor(prepared=True)`. Los identificadores corregidos usan `CAST(id AS CHAR) = %s` para comparar el valor literal completo y evitar confundir una conversión numérica implícita con ejecución de SQL.

## Exportar respuestas ya obtenidas

Pulsa **Exportar JSON** o **Exportar CSV** tras ejecutar uno o varios formularios. Se descarga el historial de respuestas de la página actual, incluidas las respuestas 503 con metadatos de consulta. Cada registro incluye fecha, caso, versión, entrada exacta, SQL, parámetros, mensaje, columnas, filas, estado HTTP y tiempo medido en milisegundos. Los indicadores de error se conservan cuando existen.

La descarga se genera en el navegador con los resultados guardados en memoria: **no hace peticiones, no vuelve a ejecutar SQL ni realiza pruebas automáticamente**. El historial conserva cada ejecución aunque se cambie la entrada o la versión. Un POST convencional incorpora su respuesta a ese historial al cargar la página; no se repite la consulta. Los fallos de transporte o validación sin resultado SQL no se presentan como ejecuciones obtenidas.

Descarga antes de recargar, navegar o cerrar: el historial no persiste entre páginas. El CSV usa UTF-8, comillas y saltos CRLF; los parámetros, columnas y filas se serializan como JSON dentro de sus celdas. JSON es la opción más directa para conservar y volver a procesar los tipos y los textos exactos. El tiempo es el medido por el servidor, incluye conexión, preparación, ejecución y lectura; no mide el trayecto de red del navegador.

## Informes y alcance fuera de banda

El identificador interno **fuera_banda** se conserva por compatibilidad. Este formulario ejecuta únicamente una **consulta en banda** y devuelve título y resumen por la misma respuesta HTTP. La técnica fuera de banda queda **fuera del alcance práctico de esta versión**: no hay un canal HTTP/DNS configurado, ni se presenta una simulación como prueba real.

Se han encontrado archivos locales de un experimento previo en `fuera_banda/` y `database/fuera_banda.sql`. Se conservan sin modificarlos, pero la aplicación no los importa, Compose no los construye ni los monta y el arranque no registra funciones de envío. La URL antigua `/api/fuera-banda` devuelve 410 con la explicación de retirada, sin contactar con ningún receptor. Las consultas de informes y `/api/ejecutar` mantienen su identificador y formato compatibles.

Si existe un contenedor receptor de aquella configuración, Compose puede avisar de un contenedor huérfano. El nuevo arranque no lo inicia ni elimina. Tampoco se borran registros de funciones que pudiera conservar un volumen antiguo; la imagen estándar usada aquí no incorpora su biblioteca. No debe reutilizarse la imagen personalizada anterior para esta versión. Los registros históricos no acreditan el funcionamiento de la versión actual.

## Práctica manual de las cuatro técnicas

Las tarjetas conservan entradas sugeridas y resultados esperados para errores de sintaxis, UNION, condiciones booleanas y retardos. **Usar esta entrada** solo copia el texto al formulario; ejecutar sigue siendo una acción manual. Mantén el espacio final de los ejemplos terminados en `-- `.

Compara cada entrada en las dos versiones. UNION muestra filas; booleana solo indica presencia o ausencia; temporal mantiene el mensaje genérico y muestra el tiempo. Para estudiar un retardo, compara varias muestras con una entrada normal: una sola respuesta lenta no demuestra la técnica. En informes, la entrada sugerida usa UNION para revelar la columna `secreto`, que la aplicación nunca muestra. `python comparar_versiones.py` ejecuta la entrada sugerida de cada caso en las dos versiones y muestra el resultado en consola. No se añaden segundo orden ni errores condicionales.

La página **http://127.0.0.1:5000/demo** lanza los nueve ataques de `ataques.py` contra las dos versiones a la vez y muestra el SQL, los parámetros y la respuesta de cada una lado a lado (`POST /api/demo` con `{"ataque": "<id>"}` o `{"caso": ..., "entrada": ...}`). En consola, `python comparar_versiones.py --explicar [--pausa] [--ataque <id>]` hace el mismo recorrido paso a paso. Los informes HTML de las pruebas se describen en el [README principal](../README.md#pruebas-e-informes).

## Pruebas y estado de validación

Desde `webPruebas/`:

```bash
env -u SQLI_INTEGRACION .venv/bin/python -B -m unittest discover -s tests -v
node --check static/app.js
node --check static/exportacion.js
node tests/test_exportacion.js
bash -n iniciar_laboratorio.sh
bash -n probar_mysql_aislado.sh
docker compose config --quiet
```

Las pruebas unitarias utilizan dobles del conector, DOM y HTTP: validan rutas, formularios, canales de respuesta, metadatos, escape HTML, separación de parámetros, cierre de conexiones y exportación sin nuevas peticiones. No acreditan ejecución SQL ni interacción con un navegador real. Node.js solo se necesita para estas comprobaciones de JavaScript.

Con MySQL disponible:

```bash
.venv/bin/python -B verificar_entorno.py --base-datos
SQLI_INTEGRACION=1 .venv/bin/python -B -m unittest discover -s tests -p test_integracion.py -v
```

`test_integracion.py` cubre operaciones normales, datos ficticios, permisos y configuración. `test_inyeccion.py` envía las mismas entradas maliciosas a las dos versiones y comprueba que la vulnerable se ve alterada (errores con datos filtrados, UNION, tautologías, extracción booleana carácter a carácter y retardos con `SLEEP`) y que la corregida las trata como datos. También comprueba que las sentencias apiladas no modifican datos ni siquiera en la versión vulnerable. Ninguna prueba contacta con receptores externos. Una base inaccesible produce un error; no se transforma en una omisión ni en una prueba superada.

```bash
SQLI_INTEGRACION=1 .venv/bin/python -B -m unittest discover -s tests -p test_inyeccion.py -v
```

Para verificar la inicialización sin utilizar ni modificar volúmenes existentes:

```bash
bash probar_mysql_aislado.sh
# Alternativa si el puerto está ocupado o se usa otro entorno Python:
SQLI_TEST_DB_PORT=13308 SQLI_TEST_PYTHON=.venv/bin/python bash probar_mysql_aislado.sh
```

El script requiere Docker Compose y las dependencias Python instaladas. Crea un proyecto con identificador aleatorio, su propia red y un volumen nuevo; publica MySQL en `127.0.0.1:13307` por defecto. Espera al arranque y ejecuta las ocho pruebas de integración y las once de inyección con las credenciales ficticias y ese puerto, incluso si `config_local.py` configura otra base. Después recarga `datos.sql` **solo en esa instancia** y comprueba que siguen existiendo 10 productos, 10 usuarios y 6 informes. Al salir elimina exclusivamente los recursos del proyecto de pruebas, incluido el volumen que acaba de crear. Un fallo de Docker, de arranque, de pruebas o de limpieza produce una salida distinta de cero. Si se interrumpe de forma no capturable, el nombre del proyecto se imprime al principio para identificar sus recursos.

Se han superado **26 pruebas Python con dobles**, **8 integraciones con MySQL real** (más la comprobación de recarga), **11 demostraciones de inyección antes/después con MySQL real** y **7 pruebas JavaScript con dobles**. Las unitarias descubren también las pruebas con MySQL real (integración e inyección) y las omiten si no se activa `SQLI_INTEGRACION`. La batería de integración fuerza ambas versiones para comprobarlas y añade pruebas específicas de los modos individuales. Los valores con apóstrofos, espacios, Unicode y caracteres especiales se prueban como datos en las cinco consultas corregidas; el uso de parámetros separados se verifica además con el doble del cursor.

El registro actual está en [verificacion/mantenimiento_20261202.md](verificacion/mantenimiento_20261202.md). [La revisión anterior](verificacion/revision_web_20261202.md) y sus evidencias se conservan como históricas. Quedan sin comprobar en esta intervención la interacción y descarga en un navegador real y una instalación limpia en otro equipo. El servidor de desarrollo de Flask está destinado al laboratorio local; no es un despliegue de producción. El historial de exportación solo vive en la página actual; el CSV conserva texto y JSON en sus celdas, y JSON mantiene directamente los tipos de la respuesta.
