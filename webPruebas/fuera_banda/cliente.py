"""Lectura y borrado del registro local; este cliente nunca hace POST."""
from http.client import HTTPException
import json
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

CLIENTE = build_opener(ProxyHandler({}))
URL = "http://127.0.0.1:8081/eventos"


class ErrorReceptor(Exception):
    pass


def consultar_registro(borrar=False):
    peticion = Request(URL, method="DELETE" if borrar else "GET")
    try:
        with CLIENTE.open(peticion, timeout=2) as respuesta:
            datos = json.loads(respuesta.read(256_000))
        if (not isinstance(datos, dict) or not isinstance(datos.get("eventos"), list)
                or type(datos.get("ultimo_id")) is not int):
            raise ValueError("Registro no válido")
        for evento in datos["eventos"]:
            if (not isinstance(evento, dict) or type(evento.get("id")) is not int
                    or not isinstance(evento.get("dato"), str)):
                raise ValueError("Evento no válido")
        return datos
    except (URLError, OSError, HTTPException, ValueError) as error:
        raise ErrorReceptor("El receptor local no está disponible.") from error
