import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch, MagicMock
from contextlib import nullcontext
from backend.northstar import apify_search as search, discovery_sync as ds

class RefreshTests(TestCase):
    def test_network_check_does_not_launch_or_expose_secrets(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'scheduled.private').write_bytes(b'example')
            with patch.object(search,'exclusive',return_value=nullcontext()), patch.object(search,'protect',return_value=b'example'), patch.object(search,'client',side_effect=search.httpx.ConnectError('sensitive')), patch.object(search,'search') as launch:
                search.tick(folder)
                search.tick(folder)
                launch.assert_not_called()
            status=search.read(folder/'status.json')
            self.assertIn('Network unavailable',status['message'])
            self.assertNotIn('sensitive',status['message'])
            self.assertAlmostEqual(status['next']-search.time.time(),300,delta=5)

    def test_unpaired_never_publishes(self):
        path=MagicMock()
        with patch.object(ds.sheets,'protect',return_value=b'{}'), patch.object(ds.sheets,'sync') as send:
            ds.refresh(path)
            send.assert_not_called()

    def test_template_has_no_business_records(self):
        data=json.loads((Path(__file__).parents[1]/'docs/discovery_views.json').read_text('utf8'))
        sheets=[r['addSheet']['properties'] for r in data['requests'] if 'addSheet' in r]
        self.assertEqual(len(set(s['sheetId'] for s in sheets)),5)
        self.assertEqual([s['title'] for s in sheets if not s['hidden']],['Northstar','All Leads','Runs'])
        self.assertNotIn('https://docs.google.com',str(data))

