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
    (3, 'Monitor de pruebas', 'pantallas', 149.00);
INSERT IGNORE INTO usuarios VALUES
    (1, 'ana', 'ana@example.test', 120.50),
    (2, 'bruno', 'bruno@example.test', 75.00),
    (3, 'carla', 'carla@example.test', 42.25);
INSERT IGNORE INTO informes VALUES
    (1, 'Informe de inventario', 'Datos ficticios del primer trimestre.', 'INFORME-FICTICIO-2026'),
    (2, 'Informe de mantenimiento', 'Sin incidencias en los equipos de prueba.', 'SOLO-LABORATORIO');
