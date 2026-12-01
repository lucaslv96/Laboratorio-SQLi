"""Único punto de conexión. No requiere el conector para renderizar la página."""
from contextlib import contextmanager


class ErrorBD(Exception):
    pass


class ErrorConexion(ErrorBD):
    """El laboratorio no ha podido abrir una sesión de base de datos."""


@contextmanager
def conectar(config):
    if config["DB_HOST"] not in ("127.0.0.1", "localhost", "::1"):
        raise ErrorConexion("DB_HOST debe ser una dirección local del laboratorio.")
    try:
        import mysql.connector
        from mysql.connector.constants import ClientFlag
    except ImportError as error:
        raise ErrorConexion("Falta mysql-connector-python. Instala requirements.txt.") from error

    conexion = None
    try:
        opciones = {
            "host": config["DB_HOST"], "port": config["DB_PORT"],
            "user": config["DB_USER"], "password": config["DB_PASSWORD"],
            "database": config["DB_NAME"], "connection_timeout": 3,
            "use_pure": True, "autocommit": True,
            "allow_local_infile": False,
            "client_flags": [-ClientFlag.MULTI_STATEMENTS],
            "init_command": "SET SESSION max_execution_time = 4000",
        }
        if config["DB_SOCKET"]:
            opciones["unix_socket"] = config["DB_SOCKET"]
        try:
            conexion = mysql.connector.connect(**opciones)
        except (mysql.connector.Error, OSError) as error:
            raise ErrorConexion(str(error)) from error
        try:
            yield conexion
        except mysql.connector.Error as error:
            raise ErrorBD(str(error)) from error
    finally:
        if conexion is not None and conexion.is_connected():
            conexion.close()
