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

Solo un volumen vacío ejecuta, por orden, `database/inicializar.sql`, `database/datos.sql` y `database/usuario_contenedor.sql`. Crean diez productos, diez usuarios y seis informes ficticios. No se ha probado una inicialización desde cero en esta revisión: se ha reutilizado el volumen existente. Si la base no está lista, revisa `docker compose logs mysql`; borrar el volumen no forma parte del procedimiento de arranque.

Para detener MySQL conservando datos: `docker compose down`. Detén Flask con `Ctrl+C`.

## Configuración y permisos

| Parámetro | Valor predeterminado |
| --- | --- |
| `DB_HOST` | `127.0.0.1`, solo se admiten destinos locales |
| `DB_PORT` | `3307` |
| `DB_USER` | `sqli_lab` |
| `DB_PASSWORD` | `SoloLaboratorio_2026!`, ficticia |
| `DB_NAME` | `sqli_laboratorio` |
| `DB_SOCKET` | Vacío, admite socket Unix local |

Se leen las variables de entorno y después `config_local.py`, que tiene prioridad. Para adaptar la configuración: `cp config_local.example.py config_local.py`. El archivo local se excluye de Git; no se cargan archivos `.env`.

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

Compara cada entrada en las dos versiones. UNION muestra filas; booleana solo indica presencia o ausencia; temporal mantiene el mensaje genérico y muestra el tiempo. Para estudiar un retardo, compara varias muestras con una entrada normal: una sola respuesta lenta no demuestra la técnica. Las demostraciones de inyección se dejan al usuario y no se han ejecutado en esta revisión. No se añaden segundo orden ni errores condicionales.

## Pruebas y estado de validación

Desde `webPruebas/`:

```bash
env -u SQLI_INTEGRACION .venv/bin/python -B -m unittest discover -s tests -v
node --check static/app.js
node --check static/exportacion.js
node tests/test_exportacion.js
bash -n iniciar_laboratorio.sh
docker compose config --quiet
```

Las pruebas unitarias utilizan dobles del conector, DOM y HTTP: validan rutas, formularios, canales de respuesta, metadatos, escape HTML, separación de parámetros, cierre de conexiones y exportación sin nuevas peticiones. No acreditan ejecución SQL ni interacción con un navegador real. Node.js solo se necesita para estas comprobaciones de JavaScript.

Con MySQL disponible:

```bash
.venv/bin/python -B verificar_entorno.py --base-datos
SQLI_INTEGRACION=1 .venv/bin/python -B -m unittest discover -s tests -p test_integracion.py -v
```

**SQLI_INTEGRACION=1 solo activa operaciones normales**, comprobación de los datos ficticios, lectura de permisos y configuración. No activa demostraciones de inyección, extracción, retardos, sentencias apiladas ni llamadas a receptores. Una base inaccesible produce un error; no se transforma en una omisión ni en una prueba superada.

Lo implementado, las comprobaciones realmente ejecutadas y lo pendiente se registran en [verificacion/revision_web_20261202.md](verificacion/revision_web_20261202.md). Las evidencias anteriores se conservan como históricas.
