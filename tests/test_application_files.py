import unittest
from contextlib import nullcontext
from unittest.mock import Mock
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile
from backend.northstar import applications as app


class ApplicationFiles(unittest.TestCase):
    def test_documents(self):
        with TemporaryDirectory() as tmp, patch.object(app,'PACKETS',Path(tmp)):
            pid=uuid4()
            data=dict(company='../Company',title='Head / Ops',template='ATS',
                      resume='First resume',letter='First letter')
            first=app.write_packet(pid,'a'*64,data)
            folder=Path(first['folder'])
            self.assertEqual(folder,Path(tmp)/pid.hex/'Resume')
            resume=Path(first['files']['resume'])
            self.assertTrue(resume.name.startswith('Resume_Company_Head_Ops_'))
            self.assertEqual(Path(first['files']['letter']).parent,folder.parent/'Cover Letters')
            self.assertEqual(first,app.write_packet(pid,'a'*64,dict(data,stage='Applied')))
            data.update(resume='New resume',letter='')
            new=app.write_packet(pid,'a'*64,data)
            self.assertEqual(new['folder'],str(folder))
            self.assertEqual(list(new['files']),['resume'])
            self.assertNotEqual(new['files']['resume'],str(resume))
            with ZipFile(resume) as doc:
                self.assertIn(b'First resume',doc.read('word/document.xml'))
            other=app.write_packet(pid,'b'*64,dict(data,company='Apollo'))
            self.assertEqual(other['folder'],str(folder))
            self.assertEqual(len(list(folder.iterdir())),3)
            self.assertNotEqual(folder,app.packet_paths(uuid4(),'a'*64,data)['resume'].parent)
            self.assertEqual(app.write_packet(pid,'a'*64,dict(data,resume='')),{})

    def test_existing_draft_and_selection(self):
        api=FastAPI()
        db=Mock()
        pid,key=uuid4(),'c'*64
        data=dict(company='Apollo',title='Operations',template='ATS',resume='CV',letter='Letter')
        db.execute.return_value.fetchall.return_value=[(key,2,data,'today')]
        db.execute.return_value.fetchone.return_value=(data,)
        app.register(api,lambda req:nullcontext((db,None,None,pid)),Mock())
        with TemporaryDirectory() as tmp,patch.object(app,'PACKETS',Path(tmp)), \
             patch.object(app.os,'startfile',create=True) as start, \
             patch.dict(app.os.environ,{'SystemRoot':r'C:\Windows'}),TestClient(api) as client:
            for kind,name in [('resume','Resume'),('letter','Cover Letters')]:
                self.assertEqual(client.post('/applications/folders/'+kind).status_code,200)
                folder=Path(tmp)/pid.hex/name
                self.assertTrue(folder.is_dir())
                start.assert_called_with(str(folder))
            self.assertEqual(client.post('/applications/folders/other').status_code,422)
            item=client.get('/applications').json()['items'][0]
            for kind,path in item['files'].items():
                self.assertTrue(Path(path).is_file())
                self.assertEqual(client.post(f'/applications/{key}/2/folder?kind={kind}').status_code,200)
                self.assertEqual(start.call_args.args[-1],f'/select,"{path}"')
            self.assertEqual(client.post(f'/applications/{key}/2/folder?kind=other').status_code,422)

    def test_cached_jd(self):
        job=dict(source='Greenhouse',url='https://example.com/job',apply='https://example.com/apply',
                 description='Long text '*600)
        with patch.object(app,'snapshot',return_value={'board':dict(jobs=[job])}):
            self.assertEqual(app.job_text(job['url']+'?gh_src=test'),job['description'])
            self.assertEqual(app.job_text(job['apply']),job['description'])
            self.assertFalse(app.job_text('https://example.org/unrelated'))

    def test_short_feed(self):
        job=dict(source='SmartRecruiters',url='https://jobs.smartrecruiters.com/Eurofins/123',
                 key='SmartRecruiters:Eurofins:123',description='Operations')
        item=dict(jobAd=dict(sections=dict(jobDescription=dict(text='<p>Lead clinics</p>'),
                                           qualifications=dict(text='Management experience'))))
        with patch.object(app,'snapshot',return_value={'board':dict(jobs=[job])}), \
             patch.object(app.httpx,'Client'),patch.object(app,'get',return_value=item) as fetch:
            self.assertIn('Management experience',app.job_text(job['url']))
            self.assertEqual(fetch.call_args.args[1],'https://api.smartrecruiters.com/v1/companies/Eurofins/postings/123')
