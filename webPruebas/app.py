"""Laboratorio SQLi local. Ejecutar con: python app.py."""
import os
from datetime import datetime, timezone
from time import perf_counter

from flask import Flask, abort, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from ataques import ATAQUES, POR_ID
from consultas import CASOS, VERSIONES, ejecutar, plantilla, preparar
from database.conexion import ErrorBD, ErrorConexion, conectar


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DB_HOST=os.environ.get("DB_HOST", "127.0.0.1"),
        DB_PORT=os.environ.get("DB_PORT", "3307"),
        DB_USER=os.environ.get("DB_USER", "sqli_lab"),
        DB_PASSWORD=os.environ.get("DB_PASSWORD", "SoloLaboratorio_2026!"),
        DB_NAME=os.environ.get("DB_NAME", "sqli_laboratorio"),
        DB_SOCKET=os.environ.get("DB_SOCKET", ""),
        SQLI_VERSION=os.environ.get("SQLI_VERSION", "ambas"),
        FLASK_PORT=os.environ.get("FLASK_PORT", "5000"),
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.from_pyfile("config_local.py", silent=True)
    if test_config is not None:
        app.config.update(test_config)

    modo = app.config["SQLI_VERSION"]
    if not isinstance(modo, str) or modo not in (*VERSIONES, "ambas"):
        raise ValueError("SQLI_VERSION debe ser ambas, vulnerables o corregidas.")
    versiones = VERSIONES if modo == "ambas" else (modo,)
    for clave in ("DB_PORT", "FLASK_PORT"):
        valor = app.config[clave]
        if (isinstance(valor, bool) or not isinstance(valor, (str, int))
                or not str(valor).isascii() or not str(valor).isdecimal()
                or not 1 <= int(valor) <= 65535):
            raise ValueError(f"{clave} debe ser un puerto entero entre 1 y 65535.")
        app.config[clave] = int(valor)

    @app.errorhandler(HTTPException)
    def error_http(error):
        respuesta = error.get_response()
        if request.path.startswith("/api/"):
            mensajes = {400: "Petición no válida.", 404: "Recurso no disponible.",
                        405: "Método no permitido.", 413: "Petición demasiado grande."}
            respuesta.data = app.json.dumps({
                "mensaje": mensajes.get(error.code, "No se pudo procesar la petición."),
                "estado_http": error.code,
            })
            respuesta.content_type = "application/json"
        return respuesta

    @app.get("/api/estado")
    def estado():
        try:
            with conectar(app.config) as conexion:
                with conexion.cursor() as cursor:
                    cursor.execute(
                        "SELECT 'productos', COUNT(*) FROM productos UNION ALL "
                        "SELECT 'usuarios', COUNT(*) FROM usuarios UNION ALL "
                        "SELECT 'informes', COUNT(*) FROM informes"
                    )
                    tablas = {tabla: int(total) for tabla, total in cursor.fetchall()}
            return jsonify(disponible=True, tablas=tablas,
                           mensaje="Base de datos conectada; las tres tablas son accesibles.")
        except ErrorBD as error:
            app.logger.warning("Comprobación de la base de datos: %s", error)
            return jsonify(disponible=False, mensaje=(
                "Base de datos no disponible. Comprueba las dependencias, "
                "el servidor y la inicialización indicados en README.md."
            )), 503

    def pagina(version=None, resultado=None):
        version = version or versiones[0]
        sql = {
            version: {caso: plantilla(version, caso) for caso in CASOS}
            for version in versiones
        }
        return render_template("index.html", casos=CASOS, consultas=sql,
                               version=version, versiones=versiones, resultado=resultado)

    @app.get("/")
    def index():
        return pagina()

    @app.route("/api/fuera-banda", methods=["GET", "DELETE"])
    def receptor():
        # Compatibilidad de URL, sin consultar ni contactar con servicios externos.
        return jsonify(disponible=False, mensaje=(
            "La técnica fuera de banda queda fuera del alcance práctico de esta versión. "
            "El formulario de informes ejecuta una consulta en banda."
        )), 410

    def entrada_valida(entrada):
        return isinstance(entrada, str) and len(entrada) <= 2000

    @app.route("/consultas/<version>/<caso>", methods=["GET", "POST"])
    def formulario(version, caso):
        if version not in versiones or caso not in CASOS:
            abort(404)
        if request.method == "GET":
            return pagina(version)
        entradas = request.form.getlist("entrada")
        if len(entradas) != 1 or not entrada_valida(entradas[0]):
            return "Se requiere un único campo entrada de hasta 2000 caracteres.", 400
        respuesta, estado_http = procesar(version, caso, entradas[0])
        return pagina(version, respuesta), estado_http

    @app.post("/api/ejecutar")
    def consultar():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify(mensaje="Se esperaba un objeto JSON."), 400
        version = datos.get("version")
        caso = datos.get("caso")
        entrada = datos.get("entrada")
        if (not isinstance(version, str) or version not in VERSIONES
                or not isinstance(caso, str) or caso not in CASOS
                or not entrada_valida(entrada)):
            return jsonify(mensaje="Caso, versión o entrada no válidos."), 400
        if version not in versiones:
            abort(404)
        respuesta, estado_http = procesar(version, caso, entrada)
        return jsonify(respuesta), estado_http

    @app.get("/demo")
    def demo():
        return render_template("demo.html", ataques=[a.resumen() for a in ATAQUES],
                               casos=CASOS, versiones=versiones)

    @app.post("/api/demo")
    def lanzar_demo():
        """Envía la misma entrada a todas las versiones habilitadas, una junto a otra."""
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify(mensaje="Se esperaba un objeto JSON."), 400
        ataque = POR_ID.get(datos.get("ataque")) if datos.get("ataque") is not None else None
        if datos.get("ataque") is not None and ataque is None:
            return jsonify(mensaje="Ataque desconocido."), 400
        caso = datos.get("caso", ataque.caso if ataque else None)
        entrada = datos.get("entrada", ataque.entrada if ataque else None)
        if not isinstance(caso, str) or caso not in CASOS or not entrada_valida(entrada):
            return jsonify(mensaje="Caso o entrada no válidos."), 400
        if ataque and (caso != ataque.caso or entrada != ataque.entrada):
            ataque = None  # Entrada modificada: sin veredicto predefinido.
        resultados = {}
        for version in versiones:
            respuesta, _ = procesar(version, caso, entrada)
            respuesta["plantilla"] = plantilla(version, caso)
            if ataque:
                respuesta["comprometida"] = ataque.comprometida(respuesta)
            resultados[version] = respuesta
        return jsonify(ataque=ataque.resumen() if ataque else None,
                       caso=caso, entrada=entrada, resultados=resultados)

    def procesar(version, caso, entrada):
        inicio = perf_counter()
        sql, parametros = preparar(version, caso, entrada)
        respuesta = {"fecha": datetime.now(timezone.utc).isoformat(),
                     "entrada": entrada, "version": version, "caso": caso,
                     "filas": [], "columnas": [],
                     "sql": sql, "parametros": parametros}
        estado_http = 200
        try:
            columnas, filas = ejecutar(app.config, version, caso, entrada)
            if caso == "booleana":
                respuesta["mensaje"] = "Registrado." if filas else "No registrado."
            elif caso == "temporal":
                respuesta["mensaje"] = "Comprobación procesada."
            else:
                respuesta.update(columnas=columnas, filas=filas,
                                 mensaje=f"Registros encontrados: {len(filas)}.")
        except ErrorConexion as error:
            app.logger.warning("Conexión de la base de datos: %s", error)
            respuesta.update(error=True, codigo="base_no_disponible", mensaje=(
                "Base de datos no disponible. Comprueba el entorno y la inicialización."
            ))
            estado_http = 503
        except ErrorBD as error:
            # Los dos canales ciegos nunca exponen filas ni detalles de error.
            app.logger.warning("Error BD en %s (%s): %s", caso, version, error)
            if caso == "booleana":
                respuesta["mensaje"] = "No registrado."
            elif caso == "temporal":
                respuesta["mensaje"] = "Comprobación procesada."
            elif caso == "errores" and version == "vulnerables":
                respuesta.update(mensaje=f"MySQL: {error}", error=True)
            else:
                respuesta.update(mensaje="No se pudo completar la consulta. Revisa MySQL y la configuración.",
                                 error=True)
        respuesta["tiempo_ms"] = round((perf_counter() - inicio) * 1000, 2)
        respuesta["estado_http"] = estado_http
        return respuesta, estado_http

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=app.config["FLASK_PORT"], debug=False)
