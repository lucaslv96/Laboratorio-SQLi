"""Contrato del conector mediante un doble; no abre una sesión MySQL."""
import sys
from types import ModuleType, SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from database.conexion import ErrorBD, ErrorConexion, conectar


class FalloConector(Exception):
    pass


class ConexionTests(TestCase):
    def setUp(self):
        self.config = dict(DB_HOST="127.0.0.1", DB_PORT=3307, DB_USER="sqli_lab",
                           DB_PASSWORD="ficticia", DB_NAME="sqli_laboratorio", DB_SOCKET="")
        mysql = ModuleType("mysql")
        self.driver = ModuleType("mysql.connector")
        self.driver.Error = FalloConector
        self.driver.connect = MagicMock()
        mysql.connector = self.driver
        constants = ModuleType("mysql.connector.constants")
        constants.ClientFlag = SimpleNamespace(MULTI_STATEMENTS=65536)
        self.modulos = patch.dict(sys.modules, {"mysql": mysql, "mysql.connector": self.driver,
                                               "mysql.connector.constants": constants})
        self.modulos.start()
        self.addCleanup(self.modulos.stop)

    def test_sesion_limitada_y_cierre(self):
        sesion = self.driver.connect.return_value
        with conectar(self.config) as conexion:
            self.assertIs(conexion, sesion)
        opciones = self.driver.connect.call_args.kwargs
        self.assertEqual(opciones["client_flags"], [-65536])
        self.assertFalse(opciones["allow_local_infile"])
        self.assertTrue(opciones["use_pure"])
        self.assertEqual(opciones["init_command"], "SET SESSION max_execution_time = 4000")
        sesion.close.assert_called_once()

    def test_socket_local_configurable(self):
        self.config["DB_SOCKET"] = "/tmp/sqli-laboratorio.sock"
        with conectar(self.config):
            pass
        self.assertEqual(self.driver.connect.call_args.kwargs["unix_socket"], self.config["DB_SOCKET"])

    def test_fallo_al_conectar_se_distingue_de_error_sql(self):
        for error in (FalloConector("sin servidor"), PermissionError("socket bloqueado")):
            with self.subTest(error=type(error).__name__):
                self.driver.connect.side_effect = error
                with self.assertRaises(ErrorConexion):
                    with conectar(self.config):
                        self.fail("No debería entrar")

    def test_error_de_consulta_cierra_la_sesion(self):
        with self.assertRaises(ErrorBD) as resultado:
            with conectar(self.config):
                raise FalloConector("consulta incorrecta")
        self.assertNotIsInstance(resultado.exception, ErrorConexion)
        self.driver.connect.return_value.close.assert_called_once()
