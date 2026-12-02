-- Inicialización no destructiva: conserva las filas que ya existen.
USE sqli_laboratorio;
CREATE TABLE IF NOT EXISTS productos (
    id INT PRIMARY KEY,
    nombre VARCHAR(80) NOT NULL,
    categoria VARCHAR(40) NOT NULL,
    precio DECIMAL(8,2) NOT NULL
);
CREATE TABLE IF NOT EXISTS usuarios (
    id INT PRIMARY KEY,
    nombre VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(120) NOT NULL UNIQUE,
    saldo DECIMAL(8,2) NOT NULL
);
CREATE TABLE IF NOT EXISTS informes (
    id INT PRIMARY KEY,
    titulo VARCHAR(80) NOT NULL,
    resumen VARCHAR(200) NOT NULL,
    secreto VARCHAR(80) NOT NULL
);
INSERT IGNORE INTO productos VALUES
    (1, 'Teclado de laboratorio', 'perifericos', 29.90),
    (2, 'Raton de laboratorio', 'perifericos', 14.50),
    (3, 'Monitor de pruebas', 'pantallas', 149.00),
    (4, 'Portatil de pruebas', 'equipos', 699.00),
    (5, 'Adaptador USB de laboratorio', 'adaptadores', 12.90),
    (6, 'Disco SSD de pruebas', 'almacenamiento', 79.90),
    (7, 'Memoria USB de laboratorio', 'almacenamiento', 9.95),
    (8, 'Auriculares de pruebas', 'audio', 24.50),
    (9, 'Router de laboratorio', 'redes', 59.00),
    (10, 'Monitor auxiliar de pruebas', 'pantallas', 119.00);
INSERT IGNORE INTO usuarios VALUES
    (1, 'ana', 'ana@example.test', 120.50),
    (2, 'bruno', 'bruno@example.test', 75.00),
    (3, 'carla', 'carla@example.test', 42.25),
    (4, 'diego', 'diego@example.test', 185.75),
    (5, 'elena', 'elena@example.test', 260.00),
    (6, 'fernando', 'fernando@example.test', 95.30),
    (7, 'gabriela', 'gabriela@example.test', 340.80),
    (8, 'hugo', 'hugo@example.test', 18.90),
    (9, 'ines', 'ines@example.test', 510.10),
    (10, 'jorge', 'jorge@example.test', 67.45);
INSERT IGNORE INTO informes VALUES
    (1, 'Informe de inventario', 'Datos ficticios del primer trimestre.', 'INFORME-FICTICIO-2026'),
    (2, 'Informe de mantenimiento', 'Sin incidencias en los equipos de prueba.', 'SOLO-LABORATORIO'),
    (3, 'Informe de copias de seguridad', 'Restauracion ficticia completada en el laboratorio.', 'COPIA-FICTICIA-2026'),
    (4, 'Informe de accesos', 'Registro simulado de accesos de usuarios de prueba.', 'ACCESOS-SIMULADOS-2026'),
    (5, 'Informe de red', 'Revision ficticia de los equipos de la red local.', 'RED-DE-LABORATORIO'),
    (6, 'Informe de auditoria', 'Resumen ficticio de las comprobaciones del ejercicio.', 'AUDITORIA-FICTICIA-2026');
