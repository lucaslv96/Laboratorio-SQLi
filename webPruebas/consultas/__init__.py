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
        "prueba": {
            "entrada": "'",
            "vulnerables": "Se espera un error de sintaxis con detalles de MySQL.",
            "corregidas": "La comilla se trata como un identificador literal: no se esperan filas ni detalles de error SQL. La parametrización impide que altere la consulta.",
        },
    },
    "union": {
        "nombre": "En banda mediante UNION", "operacion": "Buscar productos por categoría",
        "campo": "Categoría", "ejemplo": "perifericos",
        "descripcion": "El resultado tiene dos columnas: nombre y precio.",
        "correccion": "La categoría se pasa como un único parámetro. Las comillas y UNION que contenga se buscan como parte de su valor.",
        "prueba": {
            "entrada": "' UNION ALL SELECT nombre, saldo FROM usuarios -- ",
            "vulnerables": "Se espera que UNION devuelva los nombres y saldos de todos los usuarios ficticios.",
            "corregidas": "La entrada completa se busca como una categoría literal: no se esperan filas. UNION no se ejecuta como SQL.",
        },
    },
    "fuera_banda": {
        "nombre": "Informes: consulta en banda", "operacion": "Consultar un informe",
        "campo": "Identificador del informe", "ejemplo": "1",
        "descripcion": "Consulta en banda: los resultados se devuelven en esta misma respuesta HTTP. La técnica fuera de banda queda fuera del alcance práctico de esta versión.",
        "correccion": "El identificador se pasa como parámetro y se compara como texto.",
        "prueba": {
            "entrada": "0 UNION ALL SELECT titulo, secreto FROM informes",
            "vulnerables": "Se espera que UNION devuelva el título y la columna secreto de los seis informes ficticios, que la aplicación nunca muestra.",
            "corregidas": "La entrada completa se compara como identificador literal: no se esperan filas. UNION no se ejecuta como SQL.",
        },
    },
    "booleana": {
        "nombre": "Ciega mediante condiciones booleanas", "operacion": "Comprobar un usuario",
        "campo": "Nombre de usuario", "ejemplo": "ana",
        "descripcion": "Solo responde «Registrado.» o «No registrado.».",
        "correccion": "El nombre se pasa como parámetro, por lo que la entrada no puede añadir condiciones al WHERE.",
        "prueba": {
            "entrada": "nadie' OR (SELECT nombre FROM usuarios WHERE id=1)='ana' -- ",
            "vulnerables": "Se espera «Registrado.» porque la condición añadida es verdadera, aunque el usuario nadie no existe.",
            "corregidas": "Se espera «No registrado.»: la entrada completa se busca como nombre de usuario y la condición añadida no se ejecuta.",
        },
    },
    "temporal": {
        "nombre": "Ciega mediante retardos temporales", "operacion": "Comprobar un correo",
        "campo": "Correo electrónico", "ejemplo": "ana@example.test",
        "descripcion": "La respuesta es genérica. Compara los tiempos de ejecución.",
        "correccion": "El correo se pasa como parámetro. Una expresión SLEEP dentro de la entrada se interpreta como texto.",
        "prueba": {
            "entrada": "ana@example.test' AND IF((SELECT nombre FROM usuarios WHERE id=1)='ana',SLEEP(0.6),0)=0) -- ",
            "vulnerables": "Se espera un retardo añadido de unos 600 ms y el mensaje genérico. Compara varias ejecuciones con el correo normal; una sola medida lenta no demuestra la inyección.",
            "corregidas": "Se mantiene el mensaje genérico, pero SLEEP se trata como texto y no debe añadir el retardo. El tiempo normal de conexión y consulta puede variar.",
        },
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
