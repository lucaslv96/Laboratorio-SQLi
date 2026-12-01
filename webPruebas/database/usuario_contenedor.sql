-- El puerto del contenedor solo se publica en 127.0.0.1.
-- '%' permite la conexión desde el host a través del puente de Docker.
CREATE USER IF NOT EXISTS 'sqli_lab'@'%' IDENTIFIED BY 'SoloLaboratorio_2026!';
GRANT SELECT ON sqli_laboratorio.* TO 'sqli_lab'@'%';
