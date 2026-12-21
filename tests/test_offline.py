import unittest
from unittest.mock import MagicMock
from uuid import uuid4
from backend.northstar.db import check_database, tenant_transaction


class Offline(unittest.TestCase):
    def test_invalid_id(self):
        conn = MagicMock()
        with self.assertRaises(ValueError):
            with tenant_transaction(conn, "not-a-uuid"):
                self.fail()
        conn.execute.assert_not_called()

    def test_no_nested_context(self):
        conn = MagicMock()
        conn.info.transaction_status = 2
        with self.assertRaises(ValueError):
            with tenant_transaction(conn, uuid4()):
                self.fail()

    def test_local_context(self):
        conn = MagicMock()
        conn.info.transaction_status = 0
        key = uuid4()
        with tenant_transaction(conn, key) as active:
            self.assertIs(active, conn)
        conn.execute.assert_called_once_with("SELECT set_config('northstar.tenant', %s, true)", (str(key),))
        conn.transaction.return_value.__exit__.assert_called_once()

    def test_outage(self):
        self.assertFalse(check_database(MagicMock(side_effect=ConnectionError), ConnectionError))

    def test_missing_role(self):
        connect = MagicMock()
        connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = None
        self.assertFalse(check_database(connect, ConnectionError))

    def test_role_flags(self):
        for allowed in (False, True):
            connect = MagicMock()
            connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (allowed,)
            self.assertEqual(check_database(connect, ConnectionError), allowed)
