from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import tempfile, unittest, os
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from backend.northstar.analytics import build
from backend.northstar.workbook import csv_bytes,workbook
from backend.northstar import sheets


class Analytics(unittest.TestCase):
    def test_newest_first(self):
        from backend.northstar.analytics import raw_tables
        now=datetime.now(timezone.utc)
        row=dict(company='Clinic',title='Head',url='https://example.org/job',stage='Applied')
        dates=['2026-11-30','','2026-12-01']
        tables=build([(str(i),1,dict(row,applied=d),now) for i,d in enumerate(dates)],[],[],[],'2026-12-19')
        self.assertEqual([r[4] for r in tables['Applications'][1:]],['2026-12-01','2026-11-30','Unknown'])
        self.assertEqual([r[0] for r in tables['Applied month'][1:]],['2026-12','2026-11','Date unknown'])
        a,b=['2026-12-1'+d+'T01:00:00+00:00' for d in '89']
        alerts=[dict(source='x',kind='x',title=d,url='x',received=d,priority='x',terms=[]) for d in (a,b)]
        jobs=[dict(key=d,source='x',company='x',industry='x',title=d,location='India',url='x',
                   listed=True,verified=b,first_seen=d,published=pub) for d,pub in [(a,b),(b,a)]]
        with patch('backend.northstar.matching.score',return_value=dict(score=None,coverage=0)):
            raw=raw_tables({'feed':{'jobs':jobs}},None,alerts,[],now)
        self.assertEqual(raw['Raw Discovery'][1][0],b)
        self.assertEqual(raw['Raw Alerts'][1][2],b)

    def test_milestones(self):
        now=datetime.now(timezone.utc)
        row=dict(company='A & B',title='Clinic Head',url='https://example.org/job',applied='2026-12-01',
                 notes='private material',message='private material')
        rows=[('a',i,dict(row,stage=s),now) for i,s in enumerate(['Applied','Interview','Interview','Rejected'])]
        tables=build(rows,[],[],[],'2026-12-14')
        self.assertEqual(tables['Source'][1][1:],[1,1,1,0,1,100,0])
        self.assertNotIn('private material',str(tables))
        self.assertEqual(tables['Applied month'][1][0],'2026-12')
        self.assertIn(b"'=123",csv_bytes([['=123']]))
        with ZipFile(BytesIO(workbook(tables))) as z:
            for name in z.namelist():
                ET.fromstring(z.read(name))

    @unittest.skipUnless(os.name=='nt','Windows credential storage')
    def test_sync(self):
        with tempfile.TemporaryDirectory() as d,patch.object(sheets,'post') as post:
            dest=Path(d)/'token.bin'
            sheets.save(dest,dict(client={},refresh='private token'))
            self.assertNotIn(b'private token',dest.read_bytes())
            post.side_effect=[{'access_token':'test'},{'spreadsheetId':'book','sheets':[{'properties':{'sheetId':1,'title':'Dashboard'}}]}, {}, {'access_token':'test'}, {}]
            t={'Dashboard':[['Role'],['=test']]}
            self.assertEqual(sheets.sync(dest,t)['sheet'],'book')
            sheets.sync(dest,t)
            self.assertEqual(post.call_count,3)
            self.assertIn("'stringValue': '=test'",str(post.call_args))
            t['Dashboard'].append(['Updated'])
            sheets.sync(dest,t)
            self.assertEqual(post.call_count,5)

    @unittest.skipUnless(os.name=='nt','Windows credential storage')
    def test_existing_workbook(self):
        with tempfile.TemporaryDirectory() as d,patch.object(sheets,'post') as post,patch.object(sheets.httpx,'get') as get:
            dest=Path(d)/'token.bin'
            sheets.save(dest,dict(client={},refresh='fake',id='original',ids={'Dashboard':10},digest='original hash'))
            get.return_value.json.return_value={'sheets':[{'properties':{'sheetId':42,'title':'Raw Discovery'}}]}
            post.side_effect=[{'access_token':'test'}, {}, {}, {'access_token':'test'}]
            t={'Raw Discovery':[['Role'],['Clinic Head']]}
            sheets.sync(dest,t,partial=True)
            self.assertIn('original:batchUpdate',post.call_args_list[1].args[0])
            props=post.call_args_list[1].kwargs['json']['requests'][0]['addSheet']['properties']
            self.assertNotEqual(props['title'],'Raw Discovery')
            self.assertNotIn(props['sheetId'],[10,42])
            saved=sheets.json.loads(sheets.protect(dest.read_bytes(),True))
            self.assertEqual(saved['digest'],'original hash')
            self.assertEqual(saved['ids']['Dashboard'],10)
            sheets.sync(dest,t,partial=True)
            self.assertEqual(post.call_count,4)
