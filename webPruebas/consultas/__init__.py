"""Carga de plantillas y ejecución; las rutas no construyen SQL."""
from pathlib import Path

from database.conexion import conectar

BASE = Path(__file__).resolve().parent
VERSIONES = ("vulnerables", "corregidas")
CASOS = {
    "errores": {
        "nombre": "En banda mediante errores", "operacion": "Consultar un producto",
        "campo": "Identificador del producto", "ejemplo": "1",
        "descripcion": "La versión vulnerable muestra los errores devueltos por MySQL.",
        "correccion": "El identificador se pasa como parámetro y se compara como texto. La versión corregida no muestra detalles del error SQL.",
    },
    "union": {
        "nombre": "En banda mediante UNION", "operacion": "Buscar productos por categoría",
        "campo": "Categoría", "ejemplo": "perifericos",
        "descripcion": "El resultado tiene dos columnas: nombre y precio.",
        "correccion": "La categoría se pasa como un único parámetro. Las comillas y UNION que contenga se buscan como parte de su valor.",
    },
    "fuera_banda": {
        "nombre": "Fuera de banda", "operacion": "Consultar un informe",
        "campo": "Identificador del informe", "ejemplo": "1",
        "descripcion": "El canal fuera de banda está pendiente de implementación. El formulario incluye una consulta normal de informes.",
        "correccion": "El identificador se pasa como parámetro. No se ha implementado un canal de salida desde MySQL ni un receptor.",
    },
    "booleana": {
        "nombre": "Ciega mediante condiciones booleanas", "operacion": "Comprobar un usuario",
        "campo": "Nombre de usuario", "ejemplo": "ana",
        "descripcion": "Solo responde «Registrado.» o «No registrado.».",
        "correccion": "El nombre se pasa como parámetro, por lo que la entrada no puede añadir condiciones al WHERE.",
    },
    "temporal": {
        "nombre": "Ciega mediante retardos temporales", "operacion": "Comprobar un correo",
        "campo": "Correo electrónico", "ejemplo": "ana@example.test",
        "descripcion": "La respuesta es genérica. Compara los tiempos de ejecución.",
        "correccion": "El correo se pasa como parámetro. Una expresión SLEEP dentro de la entrada se interpreta como texto.",
    },
}


def plantilla(version, caso):
    if version not in VERSIONES or caso not in CASOS:
        raise ValueError("Consulta desconocida")
    return (BASE / version / f"{caso}.sql").read_text(encoding="utf-8").strip()


def ejecutar(config, version, caso, entrada):
    sql, parametros = preparar(version, caso, entrada)
    with conectar(config) as conexion:
        if version == "corregidas":
            # La plantilla permanece intacta. MySQL recibe el valor por separado.
            with conexion.cursor(prepared=True) as cursor:
                cursor.execute(sql, parametros)
                filas = cursor.fetchall()
                columnas = list(cursor.column_names)
        else:
            # Deliberadamente inseguro: la entrada pasa a formar parte del SQL.
            with conexion.cursor() as cursor:
                cursor.execute(sql)
                filas = cursor.fetchall()
                columnas = list(cursor.column_names)
    return columnas, [[str(valor) if valor is not None else None for valor in fila]
                      for fila in filas]


def preparar(version, caso, entrada):
    """Permite mostrar el mismo SQL y los parámetros que utiliza ejecutar()."""
    sql = plantilla(version, caso)
    if version == "corregidas":
        return sql, (entrada,)
    return sql.replace("{{entrada}}", entrada), None
