# Laboratorio de inyección SQL

Proyecto de la asignatura **Hacking Ético** del **Máster Universitario en Ciberseguridad**. Permite comparar consultas SQL vulnerables y parametrizadas en una aplicación web con datos ficticios, y estudiar por separado la clasificación de entradas normales y de inyección SQL mediante aprendizaje automático.

La aplicación contiene vulnerabilidades intencionadas para prácticas en un entorno local. Utilizar únicamente los datos ficticios incluidos y mantener los servicios en las direcciones locales configuradas.

## Funcionalidades y estructura

La web ofrece cinco formularios: productos por identificador, productos por categoría, informes, comprobación de usuario y comprobación de correo. `SQLI_VERSION` permite habilitar solo `vulnerables`, solo `corregidas` o `ambas` (valor predeterminado), tanto en la interfaz como en las rutas y la API. Muestra resultados, fecha, versión, estado HTTP, tiempo, plantilla SQL y parámetros. Incluye rutas HTTP convencionales por caso y versión, y exportación de las respuestas ya obtenidas en JSON y CSV. Incluye casos didácticos de errores, `UNION`, condiciones booleanas y retardos. **La técnica fuera de banda queda fuera del alcance práctico de esta versión**: el formulario de informes solo ejecuta una consulta en banda.

El experimento compara regresión logística, SVM lineal y Random Forest sobre TF-IDF de caracteres. Selecciona por F1 macro en validación, evalúa el modelo elegido en prueba y realiza una demostración con 20 entradas. Es independiente de Flask: no filtra los formularios ni sustituye las consultas parametrizadas.

```text
Code/
├── webPruebas/             # Aplicación Flask y guía de prácticas detallada
│   ├── app.py
│   ├── requirements.txt   # Dependencias de la web
│   ├── compose.yaml       # MySQL local del laboratorio
│   ├── database/          # Conexión y scripts con datos ficticios
│   ├── consultas/         # SQL vulnerable y corregido
│   ├── templates/         # HTML
│   ├── static/            # JavaScript y CSS
│   ├── tests/             # Unitarias, integración e inyección antes/después
│   ├── comparar_versiones.py # Entrada sugerida en las dos versiones
│   └── verificacion/      # Evidencias anteriores de la web
├── sqliML.ipynb            # Experimento y salidas guardadas
├── ejecutar_ml.py          # Ejecución del notebook sin Jupyter
├── requirements-ml.txt     # Dependencias del experimento
├── data/                  # Datos de entrada y copias anteriores de CSV
├── results/               # Resultados conservados y nuevas ejecuciones
└── docs/verificacion.md    # Comprobaciones y limitaciones de esta revisión
```

## Requisitos previos

Los comandos siguientes utilizan Bash en Linux. Se han comprobado Python **3.14.10**, Flask **3.1.3**, pandas **3.0.6**, scikit-learn **1.9.1** y Matplotlib **3.11.2**. Asumen que `python3` corresponde a la instalación elegida de Python; compruébalo con `python3 --version` antes de crear los entornos. Las dependencias se separan por componente; no hay que instalar las de ML para utilizar la web.

Para MySQL se proporciona la imagen `mysql:8.4`, con Docker y Docker Compose. El arranque con la imagen estándar y el volumen existente se ha comprobado en la revisión del 2 de diciembre de 2026. El requisito `mysql-connector-python==9.5.0` se conserva: [MySQL documenta su compatibilidad con Python 3.14 y MySQL 8](https://dev.mysql.com/doc/connector-python/en/connector-python-versions.html), y está instalado en el entorno web comprobado. Se necesita acceso a los paquetes y a la imagen para la instalación inicial. Node.js solo se utiliza en la comprobación opcional del JavaScript.

## Instalación y arranque de la web

1. Obtén una copia del proyecto. Si se entrega mediante Git, ejecuta:

   ```bash
   git clone https://github.com/lucaslv96/Laboratorio-SQLi.git Code
   cd Code
   ```

   Si recibes un archivo comprimido, extráelo y abre una terminal en la carpeta que contiene este README. El remoto de esta copia es `lucaslv96/Laboratorio-SQLi`.

2. Crea y activa el entorno de la web e instala sus dependencias:

   ```bash
   cd webPruebas
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   python verificar_entorno.py
   ```

3. Con Docker en ejecución, crea e inicializa MySQL:

   ```bash
   docker compose config --quiet
   docker compose up -d --wait
   python verificar_entorno.py --base-datos
   ```

   Con un volumen vacío se ejecutan, por orden, `database/inicializar.sql`, `database/datos.sql` y `database/usuario_contenedor.sql`. Crean la base `sqli_laboratorio`, una cuenta de solo lectura y diez productos, diez usuarios y seis informes ficticios. El puerto se publica en `127.0.0.1:3307`.

4. Arranca Flask desde `webPruebas/`:

   ```bash
   python app.py
   ```

   Accede a **http://127.0.0.1:5000**. Pulsa **Comprobar base de datos**, elige una versión, introduce un valor y pulsa **Ejecutar**. Prueba `1` en productos e informes, `perifericos` en categoría, `ana` en usuario y `ana@example.test` en correo. Cambia la versión y repite la entrada. Los resultados anteriores conservan la versión en que se ejecutaron. Consulta **Ver SQL utilizado y parámetros** para comparar la concatenación con la parametrización.

Los ejemplos de inyección, resultados esperados y criterios de las pruebas están en [la guía de prácticas](webPruebas/README.md).

## Configuración de la base de datos

La configuración predeterminada coincide con Compose y no requiere crear archivos locales:

| Variable | Valor del laboratorio |
| --- | --- |
| `SQLI_VERSION` | `ambas`; admite `vulnerables` o `corregidas` |
| `FLASK_PORT` | `5000`, para el arranque con `python app.py` |
| `DB_HOST` | `127.0.0.1` (solo admite destinos locales) |
| `DB_PORT` | `3307` |
| `DB_USER` | `sqli_lab` |
| `DB_PASSWORD` | `SoloLaboratorio_2026!` (ficticia) |
| `DB_NAME` | `sqli_laboratorio` |
| `DB_SOCKET` | Vacío; opcional para un socket Unix |

Se pueden exportar estas variables antes de arrancar la web. Como alternativa, desde `webPruebas/`, ejecuta `cp config_local.example.py config_local.py` y edita los valores. **`config_local.py` tiene prioridad sobre las variables de entorno** y se excluye de Git. La aplicación no carga archivos `.env`. Las claves publicadas en los scripts, Compose y el ejemplo son exclusivamente ficticias.

Por ejemplo, `SQLI_VERSION=corregidas FLASK_PORT=5002 python app.py` sirve únicamente la versión corregida en `http://127.0.0.1:5002`; las peticiones a la versión deshabilitada devuelven 404. Compose admite `DB_PORT` para cambiar el puerto publicado de MySQL; usa el mismo valor en Flask. Compose no lee `config_local.py` y sí admite su propio `.env`.

Si dispones de un servidor MySQL 8 local, puedes omitir Docker. Como administrador de esa instancia y desde `webPruebas/`:

```bash
mysql -uroot -p < database/inicializar.sql
mysql -uroot -p < database/datos.sql
cp config_local.example.py config_local.py
```

Ajusta el puerto (habitualmente `3306`) o el socket en el archivo local. No ejecutes `usuario_contenedor.sql` para esta alternativa. Si la cuenta `sqli_lab` ya existe, el script conserva su contraseña y permisos anteriores; la aplicación debe usar una cuenta del laboratorio con solo `SELECT`.

## Comprobaciones, parada y restauración

Desde `webPruebas/`, con su entorno activo:

```bash
python -m unittest discover -s tests -v
node --check static/app.js           # Opcional; requiere Node.js
node --check static/exportacion.js
node tests/test_exportacion.js
docker compose config --quiet
```

Las pruebas unitarias utilizan dobles del conector y no acreditan ejecución SQL. Las pruebas con MySQL real (ocho de integración y once de inyección) se omiten por defecto y se activan con `SQLI_INTEGRACION=1`. Con MySQL inicializado:

```bash
python verificar_entorno.py --base-datos
SQLI_INTEGRACION=1 python -m unittest discover -s tests -v
```

Para probar la inicialización desde cero sin usar volúmenes existentes, ejecuta `bash probar_mysql_aislado.sh` desde `webPruebas/`. Crea un proyecto aleatorio con su propio volumen y MySQL en `127.0.0.1:13307`, comprueba las operaciones normales, las demostraciones de inyección y la recarga de datos sin duplicados y elimina únicamente los recursos recién creados. Es la forma más sencilla de ejecutar toda la batería con una sola orden. La [guía de la web](webPruebas/README.md) explica cómo cambiar el puerto de pruebas y el intérprete Python.

Detén Flask con `Ctrl+C`. `docker compose down` detiene MySQL y conserva el volumen. Los scripts solo inicializan automáticamente un volumen vacío. No es necesario borrar volúmenes para arrancar. Recargar `datos.sql` conserva filas existentes mediante `INSERT IGNORE`; no restaura modificaciones. Al terminar con el entorno Python: `deactivate`.

## Pruebas de inyección SQL: antes y después de corregir

Las versiones conviven en paralelo: `webPruebas/consultas/vulnerables/*.sql` concatena la entrada en el SQL y `webPruebas/consultas/corregidas/*.sql` usa marcadores `%s` con consultas preparadas. Cada caso tiene el mismo nombre de archivo en las dos carpetas, así que se pueden comparar con `diff -r consultas/vulnerables consultas/corregidas`.

`webPruebas/tests/test_inyeccion.py` envía la **misma entrada maliciosa a las dos versiones** contra MySQL real y comprueba que la vulnerable se ve alterada y la corregida la trata como dato:

| Técnica | Entrada (resumen) | Vulnerable | Corregida |
| --- | --- | --- | --- |
| Errores | `'` y `1 AND EXTRACTVALUE(...)` | Error 1064; el correo de `ana` aparece en el mensaje | 0 filas, sin detalles de error |
| Tautología | `0 OR 1=1` | Devuelve los 10 productos | 0 filas |
| UNION | `' UNION ALL SELECT nombre, saldo FROM usuarios -- ` | Nombres y saldos de los 10 usuarios | 0 filas |
| UNION en informes | `0 UNION ALL SELECT titulo, secreto FROM informes` | Revela la columna `secreto` | 0 filas |
| Booleana | `nadie' OR (...)='ana' -- ` y extracción carácter a carácter | «Registrado.» y reconstruye `bruno@example.test` | Siempre «No registrado.» |
| Temporal | `... IF(...,SLEEP(0.6),0) ...` | Unos 600 ms más que la entrada normal | Sin retardo |
| Apiladas | `1; DELETE FROM productos` | Falla: sin `MULTI_STATEMENTS` y cuenta de solo `SELECT` | Falla; los datos no cambian |

Ejecución rápida desde `webPruebas/` con el entorno activo:

```bash
docker compose up -d --wait                       # MySQL del laboratorio
SQLI_INTEGRACION=1 python -m unittest tests.test_inyeccion -v
python comparar_versiones.py                      # Tabla en consola: vulnerable frente a corregida
```

O todo de una vez, en una instancia MySQL desechable: `SQLI_TEST_PYTHON=.venv/bin/python bash probar_mysql_aislado.sh`. El flujo de GitHub Actions `.github/workflows/pruebas.yml` ejecuta las pruebas unitarias, las de JavaScript y este script en cada push y pull request.

## Experimento de aprendizaje automático

Desde la raíz `Code/`, en una terminal independiente:

```bash
python3 -m venv .venv-ml
source .venv-ml/bin/activate
python -m pip install -r requirements-ml.txt
python ejecutar_ml.py
deactivate
```

El lanzador ejecuta las celdas de `sqliML.ipynb` en orden, sin abrir ventanas ni modificar el notebook. Cada ejecución crea `results/ejecuciones/<fecha_hora>/` con `resultados_sqli.csv`, `pruebas_manuales_sqli.csv`, `f1_validacion.png` y `matriz_confusion_prueba.png`. También imprime particiones, métricas y resultados manuales. Puedes detenerlo con `Ctrl+C`; la carpeta podría contener salidas parciales.

El experimento lee la copia local `data/raw/payload_full.csv` de [HttpParamsDataset, revisión fijada en el notebook](https://github.com/Morzeux/HttpParamsDataset/tree/5bfa1d5f2043e539d4d0ac7a5111686eb7c34a98); no descarga datos al ejecutarse. `data/raw/sajid576/` se conserva como recurso previo y no interviene en este experimento. Si utilizas un editor de notebooks con kernel Python, ejecuta todas las celdas desde la raíz y selecciona el entorno ML.

Los CSV y las figuras ya presentes en `results/` se conservan. Los CSV de `data/` son copias anteriores: su prueba manual contiene `rock and roll`, mientras que el notebook y `results/` contienen `lock and stock`. No son intercambiables.

## Alcance de la verificación

Consulta [el mantenimiento actual](webPruebas/verificacion/mantenimiento_20261202.md). Han pasado 26 pruebas Python con dobles, ocho integraciones con MySQL nuevo, once demostraciones de inyección antes/después con MySQL 8.4 real y siete pruebas JavaScript con dobles. Se ha comprobado la inicialización de un volumen vacío en un proyecto independiente y la recarga de datos sin duplicados, conservando los volúmenes anteriores. Quedan pendientes la interacción y descarga en un navegador real y una instalación limpia en otro equipo. [La revisión web anterior](webPruebas/verificacion/revision_web_20261202.md) y [el registro previo](docs/verificacion.md) son históricos. La técnica fuera de banda queda fuera del alcance práctico de esta versión. El clasificador usa una heurística para agrupar variantes similares, puede producir falsos positivos y sus métricas sobre este conjunto no acreditan protección de una aplicación real.
