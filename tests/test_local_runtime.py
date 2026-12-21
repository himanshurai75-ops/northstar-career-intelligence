import os
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from backend.northstar import local_runtime as rt
from backend.northstar.sheets import REDIRECT


class Runtime(unittest.TestCase):
    def test_blocked_destination(self):
        for host in [rt.BLOCKED,rt.BLOCKED.upper()+'.',rt.BLOCKED.encode()]:
            with self.assertRaises(PermissionError):
                rt.check_destination('socket.getaddrinfo',(host,443))
            with self.assertRaises(PermissionError):
                rt.check_destination('socket.connect',(None,(host,443)))
        for host in ['api.apify.com','127.0.0.1','sheets.googleapis.com']:
            rt.check_destination('socket.getaddrinfo',(host,443))

    def test_privacy(self):
        with patch.dict(os.environ,{}),patch.object(rt.sys,'addaudithook') as hook:
            rt.configure()
            hook.assert_called_once_with(rt.check_destination)
            self.assertEqual(os.environ['POWERSHELL_TELEMETRY_OPTOUT'],'1')

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_port(self):
        import northstar_desktop as desktop
        self.assertEqual(REDIRECT,'http://127.0.0.1:8102/')
        with patch.object(desktop,'probe',return_value=True) as probe:
            self.assertEqual(desktop.find_board(),REDIRECT)
            probe.assert_called_once_with(8102)
        with patch.object(desktop,'probe',return_value=False) as probe:
            self.assertIsNone(desktop.find_board())
            probe.assert_called_once_with(8102)

    @unittest.skipUnless(os.name=='nt','Windows desktop')
    def test_busy(self):
        import northstar_desktop as desktop
        with TemporaryDirectory() as tmp,patch.object(desktop,'LOCAL',Path(tmp)),patch.object(desktop,'find_board',return_value=None),patch('socket.socket') as sock,patch.object(desktop,'start') as start:
            sock.return_value.__enter__.return_value.bind.side_effect=OSError()
            with self.assertRaisesRegex(RuntimeError,'Port 8102 is occupied'):
                desktop.ready()
            start.assert_not_called()
