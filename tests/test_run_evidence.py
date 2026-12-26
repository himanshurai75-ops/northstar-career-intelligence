import unittest, tempfile, json
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
from backend.northstar import schedule as s, cloud_inbox as cloud

class RunEvidence(unittest.TestCase):
    def test_slot_status(self):
        now=datetime(2026,12,23,12,tzinfo=s.a.IST)
        t=now.replace(hour=10,minute=22).timestamp()
        with tempfile.TemporaryDirectory() as tmp,patch.object(s.a,'BASE',Path(tmp)):
            (Path(tmp)/'scheduled.private').touch()
            for message,expected in [('Completed','Completed'),('Network error','Failed'),('some requests failed','Partial'),('Unknown','Unconfirmed')]:
                run=dict(start=t,end=t+89,message='LinkedIn jobs - '+message+' | 24 results')
                with patch.object(s.a,'run_history',return_value={'a':run}):
                    row=s.schedule_table('',now)[1]
                    self.assertEqual(row[4],expected)
                    self.assertEqual(row[9:11],['10:23:29',89])
                    self.assertIn('142 min late',row[7])
                del run['end']
                with patch.object(s.a,'run_history',return_value={'a':run}):
                    self.assertEqual(s.run_table('',now,1)[1][5],'Unconfirmed')

    def test_cloud_runs(self):
        tabs={'Cloud Runs':[['Started IST','New leads','Source issues','Feeds OK','Emails checked'],['2026-12-23 07:04','0','None','109','21']],
              'Cloud Screening':[['Started IST','Run type','Source','Outcome','Count']],
              'Cloud Review':[['Found IST','Source','Role','Location','Reason','Link','Date evidence']],
              'Cloud Discovery':[['Found IST','Source','Role','Location','Priority','Link','Date evidence']]}
        self.assertEqual(cloud.parse(tabs)['runs'][0]['emails'],21)
        tabs['Cloud Runs'][1][2]='Timeout'
        self.assertEqual(cloud.parse(tabs)['runs'][0]['issue'],'Timeout')
        tabs['Cloud Runs']=[]
        with self.assertRaises(ValueError):cloud.parse(tabs)

    def test_failed_read_preserves_cache(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(cloud,'ALERTS',Path(tmp)):
            path=Path(tmp)/'example.bin'
            cloud.store(path,'book',{'items':[],'runs':[{'emails':21}]})
            state=path.parent/path.stem/'cloud.state'
            state.unlink()
            cloud.refresh(path)
            self.assertTrue(cloud.load(state)['error'])
            self.assertEqual(cloud.load(state.with_suffix('.cache'))['runs'][0]['emails'],21)
