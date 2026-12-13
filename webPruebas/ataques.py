"""Catálogo de ataques de demostración.

Cada ataque envía la misma entrada a la versión vulnerable y a la corregida.
``comprometida`` decide, a partir de la respuesta de la API, si la entrada ha
alterado la consulta. Lo usan la página de demostración (/demo), el modo
explicativo de ``comparar_versiones.py`` y las pruebas de ``tests/``.
"""
from dataclasses import dataclass, field
from typing import Callable

SECRETOS = (
    "INFORME-FICTICIO-2026", "SOLO-LABORATORIO", "COPIA-FICTICIA-2026",
    "ACCESOS-SIMULADOS-2026", "RED-DE-LABORATORIO", "AUDITORIA-FICTICIA-2026",
)
RETARDO_MS = 500


@dataclass(frozen=True)
class Ataque:
    id: str
    titulo: str
    tecnica: str
    caso: str
    entrada: str
    objetivo: str
    vulnerable: str
    corregida: str
    comprometida: Callable[[dict], bool] = field(repr=False, compare=False)
    # Las sentencias apiladas fallan también en la vulnerable (defensa en profundidad).
    esperado_vulnerable: bool = True

    def resumen(self):
        """Datos públicos del ataque, sin la función de comprobación."""
        return {
            "id": self.id, "titulo": self.titulo, "tecnica": self.tecnica,
            "caso": self.caso, "entrada": self.entrada, "objetivo": self.objetivo,
            "vulnerable": self.vulnerable, "corregida": self.corregida,
            "esperado_vulnerable": self.esperado_vulnerable,
        }


def _texto(resultado):
    return " ".join([resultado.get("mensaje", "")]
                    + [str(valor) for fila in resultado.get("filas", []) for valor in fila])


ATAQUES = (
    Ataque(
        id="comilla", titulo="Comilla suelta", tecnica="Basada en errores", caso="errores",
        entrada="'",
        objetivo="Comprobar si la entrada llega al SQL sin escapar: una comilla rompe la sintaxis.",
        vulnerable="MySQL devuelve el error 1064 y la aplicación lo muestra: confirma la inyección.",
        corregida="La comilla viaja como parámetro. Se busca un producto con id «'» y no hay filas.",
        comprometida=lambda r: bool(r.get("error")) and "1064" in r["mensaje"],
    ),
    Ataque(
        id="extractvalue", titulo="Fuga de datos en el mensaje de error", tecnica="Basada en errores",
        caso="errores",
        entrada="1 AND EXTRACTVALUE(1, CONCAT(0x7e, (SELECT email FROM usuarios WHERE id=1)))",
        objetivo="Forzar un error de XPath cuyo texto incluya el resultado de una subconsulta.",
        vulnerable="El mensaje de error contiene «~ana@example.test»: el correo de otro usuario.",
        corregida="La expresión completa se compara como texto con el id. Sin error y sin datos.",
        comprometida=lambda r: "ana@example.test" in _texto(r),
    ),
    Ataque(
        id="tautologia", titulo="Tautología OR 1=1", tecnica="En banda", caso="errores",
        entrada="0 OR 1=1",
        objetivo="Convertir el WHERE en una condición siempre verdadera.",
        vulnerable="Devuelve los 10 productos en lugar de uno solo.",
        corregida="«0 OR 1=1» no es un identificador válido: 0 filas.",
        comprometida=lambda r: len(r.get("filas", [])) > 1,
    ),
    Ataque(
        id="union-usuarios", titulo="UNION sobre la tabla de usuarios", tecnica="UNION", caso="union",
        entrada="' UNION ALL SELECT nombre, saldo FROM usuarios -- ",
        objetivo="Cerrar la cadena y añadir una segunda consulta con datos de otra tabla.",
        vulnerable="Junto a los productos aparecen los nombres y saldos de los 10 usuarios.",
        corregida="Se busca una categoría que se llame literalmente así: 0 filas.",
        comprometida=lambda r: any(fila and fila[0] == "ana" for fila in r.get("filas", [])),
    ),
    Ataque(
        id="union-informes", titulo="UNION sobre una columna oculta", tecnica="UNION",
        caso="fuera_banda",
        entrada="0 UNION ALL SELECT titulo, secreto FROM informes",
        objetivo="Leer la columna «secreto», que la aplicación nunca muestra.",
        vulnerable="Devuelve los seis valores de la columna secreto.",
        corregida="La entrada se compara entera con el identificador: 0 filas.",
        comprometida=lambda r: any(secreto in _texto(r) for secreto in SECRETOS),
    ),
    Ataque(
        id="booleana", titulo="Condición booleana inyectada", tecnica="Ciega booleana", caso="booleana",
        entrada="nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='ana' -- ",
        objetivo="Hacer una pregunta de sí/no a la base de datos a través de «Registrado.».",
        vulnerable="Responde «Registrado.» aunque el usuario «nadie» no existe: la condición fue evaluada.",
        corregida="Siempre «No registrado.»: la condición forma parte del nombre buscado.",
        comprometida=lambda r: r.get("mensaje") == "Registrado.",
    ),
    Ataque(
        id="booleana-caracter", titulo="Extracción carácter a carácter", tecnica="Ciega booleana",
        caso="booleana",
        entrada="nadie' OR SUBSTRING((SELECT email FROM usuarios WHERE id=2), 1, 1) = 'b' -- ",
        objetivo="Adivinar el primer carácter del correo de bruno. Repetido por posición, reconstruye el dato completo.",
        vulnerable="«Registrado.» confirma que el correo empieza por «b». Las pruebas reconstruyen bruno@example.test.",
        corregida="«No registrado.» para cualquier carácter: no se filtra información.",
        comprometida=lambda r: r.get("mensaje") == "Registrado.",
    ),
    Ataque(
        id="temporal", titulo="Retardo con SLEEP", tecnica="Ciega temporal", caso="temporal",
        entrada="ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)='ana',SLEEP(0.6),0)=0) -- ",
        objetivo="Sin ninguna diferencia visible, medir el tiempo: si la condición es cierta, MySQL espera 600 ms.",
        vulnerable="El mensaje es el mismo, pero la respuesta tarda unos 600 ms más.",
        corregida="Mismo mensaje y tiempo normal: SLEEP es solo texto dentro del correo.",
        comprometida=lambda r: r.get("tiempo_ms", 0) >= RETARDO_MS,
    ),
    Ataque(
        id="apiladas", titulo="Sentencias apiladas (DELETE)", tecnica="Defensa en profundidad",
        caso="errores",
        entrada="1; DELETE FROM productos",
        objetivo="Añadir una segunda sentencia que borre datos.",
        vulnerable="La inyección existe, pero falla: el conector no admite varias sentencias y la cuenta solo tiene SELECT.",
        corregida="La entrada es un parámetro: 0 filas y ningún cambio.",
        comprometida=lambda r: not r.get("error") and bool(r.get("filas")),
        esperado_vulnerable=False,
    ),
)

POR_ID = {ataque.id: ataque for ataque in ATAQUES}
