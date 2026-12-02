"""Receptor del laboratorio: POST local desde MySQL, registro volátil acotado."""
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock


class Registro:
    def __init__(self):
        self.eventos = deque(maxlen=100)
        self.ultimo_id = 0
        self.cerrojo = Lock()

    def recibir(self, dato_hex):
        if (not isinstance(dato_hex, str) or not 2 <= len(dato_hex) <= 512
                or len(dato_hex) % 2 or any(c not in "0123456789abcdef" for c in dato_hex)):
            raise ValueError("Se esperaba un dato hexadecimal de hasta 256 bytes")
        dato = bytes.fromhex(dato_hex).decode("utf-8")
        with self.cerrojo:
            self.ultimo_id += 1
            evento = {"id": self.ultimo_id, "dato": dato,
                      "fecha_utc": datetime.now(timezone.utc).isoformat()}
            self.eventos.append(evento)
        print(json.dumps(evento, ensure_ascii=False), flush=True)

    def consultar(self, borrar=False):
        with self.cerrojo:
            if borrar:
                self.eventos.clear()
            return {"eventos": list(self.eventos), "ultimo_id": self.ultimo_id}


REGISTRO = Registro()


class Receptor(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(2)

    def responder(self, codigo, datos=None):
        contenido = b"" if datos is None else json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(contenido)

    def do_GET(self):
        if self.path == "/salud":
            self.responder(200, {"disponible": True})
        elif self.path == "/eventos":
            self.responder(200, REGISTRO.consultar())
        else:
            self.responder(404, {"mensaje": "Ruta desconocida"})

    def do_DELETE(self):
        if self.path == "/eventos":
            self.responder(200, REGISTRO.consultar(borrar=True))
        else:
            self.responder(404, {"mensaje": "Ruta desconocida"})

    def do_POST(self):
        if self.path != "/recibir":
            return self.responder(404, {"mensaje": "Ruta desconocida"})
        # El receptor comparte la red de MySQL. Los POST deben venir de su loopback,
        # no del puerto publicado al host ni de otros contenedores.
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return self.responder(403, {"mensaje": "Emisor no local a MySQL"})
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
            if not 0 < longitud <= 1024:
                return self.responder(413, {"mensaje": "Tamaño no permitido"})
            datos = json.loads(self.rfile.read(longitud))
            if not isinstance(datos, dict):
                raise ValueError("Se esperaba un objeto JSON")
            REGISTRO.recibir(datos.get("dato_hex"))
        except (ValueError, UnicodeError, OSError):
            return self.responder(400, {"mensaje": "Dato no válido"})
        self.responder(204)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8081), Receptor).serve_forever()
