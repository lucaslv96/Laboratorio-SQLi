SELECT id, nombre, precio FROM productos WHERE CAST(id AS CHAR) = %s;
