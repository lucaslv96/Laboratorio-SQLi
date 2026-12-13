# Laboratorio de inyección SQL: antes y después de corregir

[![Pruebas del laboratorio](https://github.com/lucaslv96/Laboratorio-SQLi/actions/workflows/pruebas.yml/badge.svg)](https://github.com/lucaslv96/Laboratorio-SQLi/actions/workflows/pruebas.yml)
![Python](https://img.shields.io/badge/Python-3.13%20%7C%203.14-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker%20Compose-2496ED?logo=docker&logoColor=white)

Aplicación web **deliberadamente vulnerable** que muestra, con MySQL real, cómo funciona la inyección SQL y por qué las consultas preparadas la neutralizan. Cada operación existe en dos versiones que conviven lado a lado: una **vulnerable**, que concatena la entrada en el texto SQL, y una **corregida**, que la envía como parámetro. Una batería de pruebas automáticas lanza 9 ataques contra las dos y verifica en CI que la vulnerable cae y la corregida resiste.

Proyecto de la asignatura **Hacking Ético** del **Máster Universitario en Ciberseguridad**. Incluye además un experimento de aprendizaje automático para clasificar entradas normales y maliciosas.

![Demostración: el mismo ataque contra la versión vulnerable y la corregida](docs/img/demo.gif)

## Qué demuestra el proyecto

- **Explotación** de cinco técnicas sobre una base de datos real: basada en errores, `UNION`, tautologías, ciega booleana (con extracción carácter a carácter) y ciega temporal con `SLEEP`.
- **Corrección** con consultas preparadas del conector de MySQL (`cursor(prepared=True)` y marcadores `%s`), comparable línea a línea con `diff -r consultas/vulnerables consultas/corregidas`.
- **Defensa en profundidad**: cuenta de base de datos con solo `SELECT`, `MULTI_STATEMENTS` desactivado, `local_infile` y operaciones de archivo deshabilitadas, límite de tiempo por consulta y MySQL publicado solo en loopback. Por eso las sentencias apiladas (`; DELETE ...`) fallan incluso en la versión vulnerable.
- **Verificación automatizada**: 69 pruebas Python (unitarias con dobles, integración y ataques contra MySQL 8.4 en un contenedor desechable), pruebas de JavaScript y un flujo de GitHub Actions que publica un informe HTML de cada ejecución.

## Demostración lado a lado

La página **`/demo`** permite elegir un ataque y ver, para cada versión, el SQL exacto que llega a MySQL (con la entrada del usuario resaltada), los parámetros enviados por separado, la respuesta y un veredicto. La entrada se puede editar para probar variantes propias.

![UNION sobre la tabla de usuarios: la vulnerable devuelve nombres y saldos, la corregida 0 filas](docs/img/demo-union.png)

Con **Lanzar los 9 ataques** se recorre el catálogo completo y se obtiene un resumen:

![Resumen de los 9 ataques](docs/img/demo-resumen.png)

El caso basado en errores muestra cómo un mensaje de MySQL expuesto al usuario puede filtrar datos de otra tabla:

![EXTRACTVALUE filtra el correo de otro usuario en el mensaje de error](docs/img/demo-errores.png)

## Arquitectura

```mermaid
flowchart LR
    U[Navegador<br>/ y /demo] -->|POST /api/ejecutar<br>POST /api/demo| F[Flask<br>app.py]
    T[pytest / unittest<br>comparar_versiones.py] -->|cliente de pruebas| F
    F --> C[consultas/__init__.py]
    C -->|plantilla con la entrada<br>concatenada| V[consultas/vulnerables/*.sql]
    C -->|plantilla + parámetros<br>consulta preparada| K[consultas/corregidas/*.sql]
    V --> M[(MySQL 8.4<br>Docker, 127.0.0.1:3307<br>cuenta solo SELECT)]
    K --> M
    A[ataques.py<br>catálogo de 9 ataques] -.-> F
    A -.-> T
```

- `webPruebas/consultas/` contiene cada consulta dos veces, con el mismo nombre de archivo. Las rutas de Flask nunca construyen SQL: solo eligen la plantilla.
- `webPruebas/ataques.py` es la única fuente de los ataques: entrada, objetivo, explicación y una función que decide si la respuesta muestra una inyección con éxito. Lo comparten la página `/demo`, el modo explicativo de consola y las pruebas, así que lo que se enseña es exactamente lo que se verifica.

## Catálogo de ataques

| Ataque | Técnica | Entrada | Vulnerable | Corregida |
| --- | --- | --- | --- | --- |
| Comilla suelta | Errores | `'` | Error 1064 con detalles de MySQL | 0 filas, sin error |
| Fuga en el mensaje de error | Errores | `1 AND EXTRACTVALUE(1, CONCAT(0x7e, (SELECT email ...)))` | El correo de `ana` aparece en el error | 0 filas |
| Tautología | En banda | `0 OR 1=1` | Los 10 productos | 0 filas |
| UNION sobre usuarios | UNION | `' UNION ALL SELECT nombre, saldo FROM usuarios -- ` | Nombres y saldos de los 10 usuarios | 0 filas |
| UNION sobre columna oculta | UNION | `0 UNION ALL SELECT titulo, secreto FROM informes` | Los 6 valores de `secreto` | 0 filas |
| Condición booleana | Ciega booleana | `nadie' OR (SELECT nombre ...)='ana' -- ` | «Registrado.» para un usuario inexistente | Siempre «No registrado.» |
| Extracción carácter a carácter | Ciega booleana | `nadie' OR SUBSTRING((SELECT email ...), 1, 1) = 'b' -- ` | Reconstruye `bruno@example.test` | No filtra nada |
| Retardo con SLEEP | Ciega temporal | `... IF((...)='ana',SLEEP(0.6),0)=0) -- ` | Unos 600 ms más de respuesta | Tiempo normal |
| Sentencias apiladas | Defensa en profundidad | `1; DELETE FROM productos` | Falla: sin multisentencia y cuenta solo `SELECT` | 0 filas, sin cambios |

## Puesta en marcha rápida

Requisitos: Python 3.13 o superior, Docker con Docker Compose y, opcionalmente, Node.js para las pruebas de JavaScript.

```bash
git clone https://github.com/lucaslv96/Laboratorio-SQLi.git
cd Laboratorio-SQLi/webPruebas
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r requirements-dev.txt   # Flask, conector MySQL, pytest y pytest-html
docker compose up -d --wait                     # MySQL 8.4 con datos ficticios en 127.0.0.1:3307
python app.py
```

- **http://127.0.0.1:5000/demo**: demostración lado a lado.
- **http://127.0.0.1:5000**: laboratorio completo, con los cinco formularios, selector de versión, SQL y parámetros de cada ejecución y exportación de resultados en JSON y CSV.

> La aplicación contiene vulnerabilidades intencionadas. Escucha solo en `127.0.0.1`, usa datos ficticios y no debe exponerse a otras redes.

## Recorrido explicado en consola

`comparar_versiones.py --explicar` ejecuta cada ataque paso a paso: objetivo, entrada, SQL resultante en cada versión con la parte del usuario resaltada, respuesta de MySQL, veredicto y explicación. Con `--pausa` espera a pulsar Intro entre ataques, útil para presentarlo en directo.

```bash
python comparar_versiones.py --explicar --pausa
python comparar_versiones.py --explicar --ataque booleana --ataque temporal
python comparar_versiones.py                     # Tabla breve con la entrada sugerida de cada caso
```

![Modo explicativo en consola](docs/img/terminal-explicar.png)

## Pruebas e informes

| Conjunto | Archivo | MySQL | Qué cubre |
| --- | --- | --- | --- |
| Unitarias | `test_aplicacion.py`, `test_conexion.py`, `test_configuracion.py`, `test_demo.py` | No (dobles) | Rutas, validación, escapado HTML, modos de versión, API de la demo |
| Integración | `test_integracion.py` | Sí | Operaciones normales, permisos de la cuenta, configuración de MySQL |
| Inyección | `test_inyeccion.py` | Sí | 11 escenarios detallados: extracción ciega completa, medianas de tiempo, formulario HTML |
| Catálogo | `test_catalogo_ataques.py` | Sí | Cada ataque de `ataques.py` contra cada versión (18 pruebas) |
| JavaScript | `test_exportacion.js` | No | Exportación de resultados |

Desde `webPruebas/`, con el entorno activo y MySQL en marcha:

```bash
python -m pytest                                   # Sin MySQL: solo unitarias (el resto se omite)
SQLI_INTEGRACION=1 python -m pytest \
    --informe-ataques=informe/ataques.html \
    --html=informe/pruebas.html --self-contained-html
```

`informe/ataques.html` es una matriz ataque × versión: en rojo cuando la consulta concatenada se ve alterada, en verde cuando la preparada resiste, y en rojo sólido si alguna prueba no se comporta como se espera. `informe/pruebas.html` es el informe detallado de pytest-html, con lo que comprueba cada prueba y el efecto observado en MySQL.

![Informe HTML de los ataques](docs/img/informe-ataques.png)

Para ejecutarlo todo en una instancia de MySQL **desechable** (volumen nuevo en `127.0.0.1:13307`, eliminado al terminar):

```bash
SQLI_TEST_PYTHON=.venv/bin/python SQLI_INFORME_DIR=informe bash probar_mysql_aislado.sh
```

Sin `SQLI_INFORME_DIR` usa solo `unittest`, sin dependencias de desarrollo. **GitHub Actions** (`.github/workflows/pruebas.yml`) ejecuta las unitarias, las de JavaScript y este script en cada push y pull request, y adjunta los dos informes HTML como artefacto `informe-pruebas` de la ejecución.

## Estructura

```text
Laboratorio-SQLi/
├── webPruebas/                 # Aplicación Flask (guía detallada en webPruebas/README.md)
│   ├── app.py                  # Rutas, API y página /demo
│   ├── ataques.py              # Catálogo de ataques compartido por demo, consola y pruebas
│   ├── comparar_versiones.py   # Comparación en consola y modo --explicar
│   ├── consultas/
│   │   ├── vulnerables/*.sql   # Entrada concatenada ({{entrada}})
│   │   └── corregidas/*.sql    # Marcadores %s y consulta preparada
│   ├── database/               # Conexión endurecida y scripts con datos ficticios
│   ├── templates/, static/     # Interfaz del laboratorio y de la demo
│   ├── tests/                  # Unitarias, integración, inyección, catálogo e informes (conftest.py)
│   ├── compose.yaml            # MySQL 8.4 local
│   └── probar_mysql_aislado.sh # Batería completa en MySQL desechable
├── docs/img/                   # Capturas y GIF de este README
├── sqliML.ipynb, ejecutar_ml.py  # Experimento de clasificación con aprendizaje automático
├── data/, results/             # Datos y resultados del experimento
└── .github/workflows/pruebas.yml
```

## Referencia

### Instalación paso a paso

La [guía de `webPruebas`](webPruebas/README.md) detalla la instalación sin Docker, las rutas HTTP convencionales, la API, los modos `SQLI_VERSION=vulnerables|corregidas|ambas` y los permisos de la cuenta de MySQL.

### Configuración de la base de datos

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

### Parada y restauración

Detén Flask con `Ctrl+C`. `docker compose down` detiene MySQL y conserva el volumen. Los scripts solo inicializan automáticamente un volumen vacío. No es necesario borrar volúmenes para arrancar. Recargar `datos.sql` conserva filas existentes mediante `INSERT IGNORE`; no restaura modificaciones. Al terminar con el entorno Python: `deactivate`.

### Experimento de aprendizaje automático

Desde la raíz del repositorio, en una terminal independiente:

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

### Alcance y limitaciones

En cada push, GitHub Actions ejecuta 32 pruebas Python con dobles, 8 de integración, 11 escenarios de inyección y 18 pruebas del catálogo de ataques contra un MySQL 8.4 recién creado, además de las pruebas de JavaScript. La página `/demo` se ha comprobado en Chromium. La técnica fuera de banda queda fuera del alcance práctico de esta versión: el formulario de informes ejecuta una consulta en banda. El clasificador de aprendizaje automático usa una heurística para agrupar variantes similares, puede producir falsos positivos y sus métricas sobre este conjunto no acreditan la protección de una aplicación real; no sustituye a las consultas parametrizadas. Los registros de [mantenimiento](webPruebas/verificacion/mantenimiento_20261202.md), de [revisión web](webPruebas/verificacion/revision_web_20261202.md) y de [verificación](docs/verificacion.md) anteriores son históricos.
