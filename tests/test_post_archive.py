from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timedelta
import httpx
from backend.northstar import apify_search as a
from backend.northstar.analytics import apify_table

class Posts(TestCase):
    def test_search(self):
        now=datetime.now(a.IST)
        q=[a.payload('Hiring posts',4,now+timedelta(days=i)) for i in range(3)]
        self.assertEqual(len(set(sum([x['searchQueries'] for x in q],[]))),8)
        self.assertEqual(datetime.fromisoformat(q[0]['postedLimitDate']),now-timedelta(hours=72))
        for item in q:
            daily=item['searchQueries'][0]
            self.assertIn('telehealth',daily)
            self.assertNotIn('India',daily)
            self.assertIn('looking for',daily)
            self.assertEqual(len(item['searchQueries']),4)
        self.assertEqual(q[0]['maxPosts'],4)
        cycle=[a.payload('Hiring posts',4,now+timedelta(days=i))['searchQueries'] for i in range(6)]
        self.assertTrue(all('hospital operations' in item[1] for item in cycle))
        self.assertEqual(len(set(sum(cycle,[]))),14)

    def test_recover(self):
        with TemporaryDirectory() as tmp,patch.object(a,'BASE',Path(tmp)),patch.object(a,'protect',return_value=b'test'):
            f=Path(tmp)/'demo'
            a.save(f/'scheduled.private',b'test')
            a.save(f/'runs.json',{'1':dict(start=1,end=2,run_id='a'*17,message='Run | LinkedIn posts | 2 results')})
            rows=[dict(id='7538650610087354369',content='Hiring '+('details '*150)),dict(linkedinUrl='https://www.linkedin.com/posts/test-activity-7538650610087354369-aa',content='Hiring')]
            def get(r):
                self.assertEqual(r.method,'GET')
                return httpx.Response(200,json=rows if 'items' in r.url.path else {'data':dict(status='SUCCEEDED',defaultDatasetId='abc')})
            with patch.object(a,'client',return_value=httpx.Client(base_url='https://example.org',transport=httpx.MockTransport(get))) as client:
                a.recover_posts(f)
                a.recover_posts(f)
                self.assertEqual(client.call_count,1)
            self.assertEqual(len(apify_table('demo')),2)
            self.assertEqual(apify_table('demo')[1][2],rows[0]['content'])
            self.assertEqual(len(a.read(next((f/'post-runs').glob('*.json')))['rows']),2)

    def test_telehealth(self):
        url='https://www.linkedin.com/posts/recruiter_head-telehealth-mumbai-share-7538865183675506689-ao96/'
        text='We are looking for an experienced #Head - #Telehealth for a consumer healthcare organisation in #Mumbai. Doctor management, consultation delivery and patient experience. MBBS an added advantage. Interested candidates can share their updated profiles via DM.'
        self.assertEqual(a.link(url)[:2],('LinkedIn Posts','7538865183675506689'))
        for body in [text, text+' #Hiring', 'Seeking an experienced Head of Telemedicine, Mumbai. Interested candidates please DM.']:
            self.assertEqual(len(a.collect([dict(url=url,title=body)],datetime.now(a.IST))[0]),1)
        for body in [text+' Applications closed', 'Looking for a new job as a telehealth head in Mumbai #Hiring']:
            self.assertFalse(a.collect([dict(url=url,title=body)],datetime.now(a.IST))[0])
        with TemporaryDirectory() as tmp,patch.object(a,'BASE',Path(tmp)):
            f=Path(tmp)/'demo'
            a.store_leads(f,[dict(url=url,content=text)],datetime.now(a.IST),'Hiring posts')
            item=dict(linkedinUrl='https://www.linkedin.com/posts/recruiter_activity-7538865183675506789-aa',urn='urn:li:share:7538865183675506689',content=text)
            self.assertEqual(a.store_leads(f,[item],datetime.now(a.IST),'Hiring posts')['added'],0)
