-- Ejecutar como administrador local de MySQL, seguido de database/datos.sql.
CREATE DATABASE IF NOT EXISTS sqli_laboratorio
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'sqli_lab'@'localhost' IDENTIFIED BY 'SoloLaboratorio_2026!';
GRANT SELECT ON sqli_laboratorio.* TO 'sqli_lab'@'localhost';
