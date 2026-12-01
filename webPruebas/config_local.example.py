# Opcional: copiar como config_local.py y adaptar a tu MySQL local.
DB_HOST = "127.0.0.1"
DB_PORT = 3307  # MySQL de compose.yaml; usar 3306 para un servidor ya instalado.
DB_USER = "sqli_lab"
DB_PASSWORD = "SoloLaboratorio_2026!"
DB_NAME = "sqli_laboratorio"
# Alternativa a TCP: por ejemplo /var/lib/mysql/mysql.sock en Fedora.
DB_SOCKET = ""
