from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone
from unittest import TestCase
from unittest.mock import patch
from backend.northstar import apify_search as a
from backend.northstar.analytics import activity_table

class RunHistory(TestCase):
    def test_profile_history(self):
        with TemporaryDirectory() as tmp,patch.object(a,'BASE',Path(tmp)),patch('backend.northstar.discovery.CACHE',Path(tmp)/'cache'),patch('backend.northstar.analytics.snapshot',return_value={}),patch('backend.northstar.analytics.ALERTS',Path(tmp)):
            folder=Path(tmp)/'one'
            a.save(folder/'status.json',dict(started=100,finished=124,message='India feed - 0 links'))
            history=a.run_history(folder)
            history['200']=dict(start=200,end=201,message='Hiring posts - Network error')
            a.save(folder/'runs.json',history)
            events=[(datetime.fromtimestamp(150,timezone.utc),'Account change')]
            table=activity_table(events,'one')
            self.assertEqual(len(table),4)
            self.assertEqual(table[0],['Time (IST)','Activity','Source','Output'])
            self.assertEqual(table[1][1:],['Apify run','LinkedIn posts','Network error (1s)'])
            self.assertEqual(table[2][1],'Account change')
            self.assertIn('24s',table[3][3])
            self.assertEqual(len(activity_table([],'two')),1)
