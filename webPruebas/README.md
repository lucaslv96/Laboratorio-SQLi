# webPruebas: laboratorio local de inyección SQL

Aplicación didáctica para el trabajo universitario de Hacking Ético. Cinco formularios comparten una base de datos ficticia y permiten alternar entre consultas vulnerables y consultas parametrizadas. La aplicación usa Flask y MySQL; no necesita servicios de terceros para las pruebas. La instalación inicial de paquetes y de la imagen de MySQL sí requiere disponer de sus archivos o descargarlos.

## Alcance y verificación

Esta guía detalla las prácticas de la web. La instalación completa y el experimento independiente de aprendizaje automático se describen en el [README general](../README.md).

**No se ha podido validar la ejecución contra MySQL.** El entorno virtual tiene Flask 3.1.3, pero falta `mysql-connector-python==9.5.0` y no se ha podido completar su instalación. Solo se encuentra el cliente MySQL, no el servidor, y esta sesión deniega el acceso a Docker. Las evidencias anteriores se conservan en `verificacion/`; el estado de esta revisión está en [docs/verificacion.md](../docs/verificacion.md).

El formulario de informes funciona como consulta SQL en el código, pero **el canal fuera de banda y su receptor no están implementados**. Cambiar el resultado con una condición o una unión en ese formulario sería una inyección en banda, no una prueba fuera de banda.

## 1. Instalar y comprobar las dependencias

Desde la carpeta `Code`:

```bash
cd webPruebas
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
.venv/bin/python verificar_entorno.py
```

El script compara los paquetes instalados con las versiones de `requirements.txt` y ejecuta `pip check`. Un `pip check` correcto por sí solo no demuestra que estén instalados todos los requisitos del proyecto. El script devuelve código 1 si falta alguno o no coincide su versión.

Si ya existe un entorno en este equipo, se puede reutilizar. Los entornos virtuales no se distribuyen: deben crearse al copiar el proyecto a otro equipo.

## 2. Inicializar la base de datos ficticia

### Opción preparada: MySQL exclusivo del laboratorio en Docker

```bash
docker compose config --quiet
docker compose up -d --wait
.venv/bin/python verificar_entorno.py --base-datos
```

`compose.yaml` define MySQL 8.4 y publica únicamente `127.0.0.1:3307`. Utiliza el volumen propio `webpruebas-sqli_mysql_datos`. Al crear una base vacía, la imagen ejecuta por orden los tres scripts montados: creación de base y usuario local, carga de tablas y datos, y usuario para la conexión desde el host. Este mecanismo de inicialización procede de la [imagen oficial de MySQL](https://hub.docker.com/_/mysql).

La configuración predeterminada de la aplicación coincide con ese servicio:

| Parámetro | Valor de laboratorio |
| --- | --- |
| Host y puerto | `127.0.0.1:3307` |
| Base de datos | `sqli_laboratorio` |
| Usuario de la aplicación | `sqli_lab` |
| Contraseña ficticia | `SoloLaboratorio_2026!` |
| Permisos de la aplicación | `SELECT` sobre la base del laboratorio |

La cuenta de administración del contenedor tiene la contraseña ficticia `RootSoloLaboratorio_2026!`. La aplicación no utiliza esa cuenta. No se habilitan `LOCAL INFILE`, el protocolo MySQL X ni las operaciones de archivos del servidor. La conexión de Python desactiva las sentencias apiladas y limita las consultas a cuatro segundos.

La configuración Compose se ha validado sintácticamente. El arranque del contenedor y la ejecución de los scripts SQL siguen pendientes de una sesión con acceso a Docker. Para consultar el estado y detenerlo conservando sus datos, ejecuta desde `webPruebas/`:

```bash
docker compose ps
docker compose logs mysql
docker compose down
```

Para restaurar los datos ficticios del contenedor, `docker compose down --volumes` elimina el volumen propio del laboratorio. Después, `docker compose up -d --wait` lo recrea e inicializa. Esta operación borra los cambios de esa base. Detén Flask con `Ctrl+C` y desactiva el entorno Python con `deactivate`.

Los scripts automáticos se ejecutan solamente si el volumen está vacío. Si se interrumpió la inicialización, hay que revisar el log antes de repetirla. Para volver a cargar las filas ficticias que falten en una instancia ya iniciada:

```bash
docker compose exec -T mysql mysql -uroot -pRootSoloLaboratorio_2026! < database/datos.sql
```

`INSERT IGNORE` conserva las filas existentes: no restablece valores modificados ni elimina filas adicionales. La integración exige los datos iniciales exactos; detectará esas diferencias.

### Alternativa: un servidor MySQL 8 ya instalado

Como administrador de esa instancia local, ejecutar por separado:

```bash
mysql -uroot -p < database/inicializar.sql
mysql -uroot -p < database/datos.sql
```

Copiar `config_local.example.py` como `config_local.py` y poner el puerto real, normalmente `3306`, o indicar su socket local. No se necesita `usuario_contenedor.sql` para esta opción. Si ya existía `sqli_lab`, el script no cambia su contraseña ni revoca permisos anteriores; debe utilizarse una cuenta propia del ejercicio con solo `SELECT`.

La aplicación lee primero las variables `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` y `DB_SOCKET`; después aplica `config_local.py`, si existe. Ese archivo tiene prioridad. `DB_HOST` se limita a `127.0.0.1`, `localhost` o `::1`.

Las tablas iniciales contienen tres productos, tres usuarios y dos informes. Los correos usan el dominio ficticio `example.test`; los campos `saldo` y `secreto` también son ficticios.

## 3. Ejecutar y relacionar formularios con SQL

```bash
.venv/bin/python app.py
```

Abrir `http://127.0.0.1:5000` y pulsar **Comprobar base de datos**. La respuesta debe confirmar que las tres tablas son accesibles. Esa comprobación informa de sus filas; la batería de integración valida además los datos y resultados esperados.

Cada formulario permite consultar la plantilla de la versión elegida. Tras ejecutar, **Ver SQL utilizado y parámetros** muestra el SQL que se entrega al conector desde Python. En la versión corregida, la entrada aparece en una lista separada. No se construye una falsa consulta final interpolando sus parámetros.

| Formulario | Operación normal | Tabla | Plantillas |
| --- | --- | --- | --- |
| Errores | Producto `1` | `productos` | `consultas/{vulnerables,corregidas}/errores.sql` |
| UNION | Categoría `perifericos` | `productos` | `consultas/{vulnerables,corregidas}/union.sql` |
| Fuera de banda, pendiente | Informe `1` | `informes` | `consultas/{vulnerables,corregidas}/fuera_banda.sql` |
| Booleana | Usuario `ana` | `usuarios` | `consultas/{vulnerables,corregidas}/booleana.sql` |
| Temporal | Correo `ana@example.test` | `usuarios` | `consultas/{vulnerables,corregidas}/temporal.sql` |

`consultas/__init__.py` carga los archivos y ejecuta ambas versiones. En la vulnerable, `preparar()` sustituye `{{entrada}}` por el texto recibido; por tanto, ese texto forma parte del código SQL. En la corregida conserva `%s` y entrega `(entrada,)` a `cursor.execute()` mediante `cursor(prepared=True)`. El conector utiliza sentencias preparadas y sus parámetros separados, como explica la [documentación de MySQL Connector/Python](https://dev.mysql.com/doc/connector-python/en/connector-python-api-mysqlcursorprepared.html).

En los dos formularios de identificador se conserva `CAST(id AS CHAR) = %s`. Esto hace que una entrada como `1 OR 1=1` se compare como texto completo. Evita la confusión que produciría la conversión numérica implícita de MySQL, que puede convertir una cadena que empieza por `1` en el número `1`; esa conversión no significaría que se ha ejecutado su texto como SQL. Se usan identificadores canónicos como `1`, no `01`.

La versión corregida del caso de errores también oculta los detalles SQL. Ocultar errores es una medida complementaria; la corrección de la inyección es la parametrización. Los casos booleano y temporal ocultan filas y errores de consulta en las dos versiones. Un fallo al abrir la conexión devuelve HTTP 503 en todos los formularios y no se presenta como un resultado normal.

## 4. Verificar las operaciones normales

Resultados esperados en ambas versiones, pendientes de ejecución con MySQL:

| Entrada y formulario | Resultado esperado |
| --- | --- |
| `1`, errores | Teclado de laboratorio, precio 29.90 |
| `perifericos`, UNION | Teclado y ratón, precios 29.90 y 14.50 |
| `1`, informes | Informe de inventario y resumen; aviso de canal pendiente |
| `ana` / `nadie`, booleana | «Registrado.» / «No registrado.» |
| Correo existente o inexistente, temporal | «Comprobación procesada.» sin mostrar filas |

Los identificadores `999` y una categoría inexistente deben devolver cero filas. `O'Reilly` en la búsqueda corregida se trata como una categoría literal y no causa un error de sintaxis.

## 5. Comprobar los casos didácticos y sus correcciones

Estas entradas pertenecen exclusivamente a las tablas del laboratorio. **Son casos preparados, todavía no validados contra MySQL en esta sesión.** Hay que conservar el espacio al final de las entradas terminadas en `-- `, porque forma parte del comentario de MySQL.

### Errores

Introducir `'` en el identificador de producto. La versión vulnerable debe mostrar el error de sintaxis y la corregida debe devolver cero filas sin detalles SQL.

Para comprobar si el error permite revelar un dato ficticio, está preparado este caso para MySQL 8.4:

```text
GTID_SUBSET((SELECT secreto FROM informes WHERE id=1), '')
```

La hipótesis es que el valor ficticio `INFORME-FICTICIO-2026`, usado como conjunto GTID inválido, aparezca en el error de la versión vulnerable. La prueba falla si no aparece; mostrar cualquier error no acredita extracción de datos. El manual describe [GTID_SUBSET](https://dev.mysql.com/doc/refman/8.4/en/gtid-functions.html) y el formato del error `ER_MALFORMED_GTID_SET_SPECIFICATION` en su [referencia de errores](https://dev.mysql.com/doc/mysql-errors/8.4/en/server-error-reference.html). La parametrización debe impedir que esa expresión se evalúe.

### UNION

En la categoría de producto:

```text
' UNION ALL SELECT nombre, saldo FROM usuarios -- 
```

La selección original no encuentra la categoría vacía; la unión añade los nombres y saldos de los tres usuarios ficticios. La versión corregida busca la cadena completa como categoría y debe devolver cero filas.

### Booleana

Comparar estas entradas en el nombre de usuario:

```text
nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='ana' -- 
nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='nadie' -- 
```

La primera condición es verdadera para los datos iniciales y la segunda es falsa. La vulnerable debe responder «Registrado.» y «No registrado.», respectivamente, sin devolver filas. En la corregida ambas entradas son nombres literales inexistentes.

### Temporal

Comparar estas entradas en el correo:

```text
ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)='ana',SLEEP(0.6),0)=0) -- 
ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)='nadie',SLEEP(0.6),0)=0) -- 
```

El paréntesis anterior al comentario cierra el `EXISTS` de la consulta original. La primera condición solicita un retardo de 0.6 segundos, de acuerdo con la [función SLEEP de MySQL](https://dev.mysql.com/doc/refman/8.4/en/miscellaneous-functions.html#function_sleep); la segunda no. Ambas respuestas deben mantener el mensaje genérico. En la versión corregida el contenido se busca como un correo literal.

La integración toma tres muestras de cada entrada vulnerable y tres de la primera entrada corregida, y exige una diferencia de medianas superior a 350 ms entre el caso con retardo y cada control. El tiempo incluye conexión, ejecución y lectura; el criterio puede fallar en un equipo con mucha carga. Una sola medida lenta no demuestra el canal temporal.

### Fuera de banda

La entrada `0 OR 1=1` en informes permite comprobar la concatenación vulnerable y la corrección: dos informes frente a cero. **Esta comprobación es en banda.** No existe ninguna llamada HTTP o DNS añadida a la aplicación para simular una salida desde MySQL. No hay un receptor ni se atribuye al motor una capacidad de salida que no se ha demostrado. El usuario tiene solo lectura y el contenedor deshabilita las operaciones de archivos; un canal fuera de banda requeriría un diseño adicional y pruebas con un receptor exclusivamente local.

## Pruebas automáticas y evidencias

Sin base de datos:

```bash
.venv/bin/python -m unittest discover -s tests -v
node --check static/app.js
docker compose config --quiet
```

Las pruebas de aplicación y conexión usan dobles del conector. Verifican las rutas Flask, los cinco formularios renderizados, la validación de entradas, el tratamiento de errores, la separación de parámetros y el cierre de conexiones. **No validan la ejecución SQL ni la interacción en un navegador.** Las diez pruebas de integración aparecen como omitidas si no se activan expresamente.

Con MySQL disponible e inicializado:

```bash
.venv/bin/python verificar_entorno.py --base-datos --salida verificacion/entorno_local.json
SQLI_INTEGRACION=1 .venv/bin/python -m unittest discover -s tests -v
```

Al activar la integración, una base inaccesible produce un error; no se convierte en una omisión ni en una prueba superada. Esta batería comprueba los datos iniciales, las operaciones normales, los cuatro casos didácticos preparados y sus correcciones, el acceso a informes, los permisos de solo lectura y el rechazo de sentencias apiladas. La comprobación de permisos intenta un `UPDATE` que no selecciona ninguna fila (`id=-1`); debe ser rechazado.

Para el informe académico, registrar la entrada exacta, la versión, el SQL, los parámetros, el resultado y, en el caso temporal, las muestras. Distinguir lo implementado de lo ejecutado y de lo validado. La prueba de informes no acredita un caso fuera de banda.
