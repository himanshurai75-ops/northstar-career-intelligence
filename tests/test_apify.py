import json
import unittest
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch,Mock
from uuid import uuid4
from datetime import datetime,timezone,timedelta
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.northstar import apify_search as a
from backend.northstar.alerts import read_alerts

class Search(unittest.TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(a,'BASE',root/'apify'))
        self.enterContext(patch.object(a,'ALERTS',root/'alerts'))
        self.pid=uuid4()
        self.folder=a.BASE/self.pid.hex
        self.now=datetime.now(timezone.utc)
        self.now=self.now.astimezone(a.IST).replace(hour=12)
        self.enterContext(patch.object(a,'datetime',wraps=datetime)).now.return_value=self.now
        self.plan=dict(tier='FREE',monthlyBasePriceUsd=0,monthlyUsageCreditsUsd=5,isEnabled=True)
        self.limits=dict(monthlyUsageCycle=dict(startAt=(self.now-timedelta(days=2)).isoformat(),
            endAt=(self.now+timedelta(days=28)).isoformat()),current=dict(monthlyUsageUsd=0.5),
            limits=dict(maxMonthlyUsageUsd=5))
        self.posts=[]
        self.rows=[dict(title='Hospital Operations Head India',url='https://www.linkedin.com/jobs/view/123456789/')]
        self.enterContext(patch.object(a,'client',lambda token:httpx.Client(
            base_url='https://api.apify.com/v2/',transport=httpx.MockTransport(self.http))))

    def http(self,r):
        if r.url.path=='/v2/users/me':
            value=dict(id='abc',plan=self.plan)
        elif r.url.path=='/v2/users/me/limits':
            value=self.limits
        elif r.url.path=='/v2/acts/actorforgehq~linkedin-jobs-scraper/runs':
            self.posts.append(r)
            self.assertEqual(r.url.params['maxTotalChargeUsd'],'0.03')
            self.assertTrue(json.loads(r.content)['onlyNew'])
            value=dict(status='SUCCEEDED',defaultDatasetId='ok')
        elif r.url.path=='/v2/datasets/ok/items':
            return httpx.Response(200,json=[dict(row,postedAt=self.now.isoformat()) for row in self.rows])
        else:
            raise AssertionError(r.url)
        return httpx.Response(200,json=dict(data=value))

    def test_budget(self):
        now=self.now.timestamp()
        with a.client('') as c:
            info=a.account(c,self.now)
            self.assertEqual(a.reserve(dict(info,used=4),now),(None,info['reset']+60))
            self.assertIsNone(a.reserve(info,info['reset']-10)[0])
            self.assertEqual(a.reserve(info,now)[0][2],3)
            self.assertEqual(a.reserve(info,now)[0][0],'Hiring posts')
            for day in range(28):
                for _ in range(5):
                    a.reserve(info,now+86400*day)
            state=a.read(a.BASE/(info['owner']+'.json'))
            self.assertEqual(state['spent'],{'LinkedIn jobs':84,'Hiring posts':112,'iimjobs':56,'India feed':40,'Indeed':20})
            self.assertLessEqual(float(state['high']),4)
            self.assertEqual(a.reserve(dict(info,cycle='new',used=3.98),now)[0][2],2)
            self.plan['tier']='STARTER'
            with self.assertRaises(ValueError):
                a.account(c,self.now)
            self.plan['tier']='FREE'
            del self.limits['current']['monthlyUsageUsd']
            with self.assertRaises(KeyError):
                a.account(c,self.now)

    def test_five_sources(self):
        for name,actor,hour,days,limit,cents in a.PLAN:
            hours={'iimjobs':96,'India feed':168,'Indeed':168}.get(name,72)
            boundary=self.now-timedelta(hours=hours)
            def reply(req):
                if req.method=='POST':
                    self.assertEqual(req.url.path,'/v2/acts/'+actor+'/runs')
                    if name=='Indeed':
                        self.assertEqual(json.loads(req.content)['country'],'IN')
                        self.assertEqual(json.loads(req.content)['maxItemsPerSearch'],8)
                    body=json.loads(req.content)
                    if name in ('India feed','iimjobs'):
                        self.assertEqual(body['postedWithinDays'],hours//24+1)
                    if name=='India feed':
                        self.assertEqual(body['boards'],['naukri'])
                        self.assertLess(body['maxCostPerBoardUsd'],cents/100)
                        self.assertEqual(req.url.params['memory'],'512')
                    else:
                        self.assertEqual(float(req.url.params['maxTotalChargeUsd']),cents/100)
                    return httpx.Response(200,json={'data':dict(status='SUCCEEDED',defaultDatasetId='ok')})
                sample={'LinkedIn jobs':self.rows[0],
                    'Hiring posts':dict(content='Hiring Head of Operations India hospital',linkedinUrl='https://www.linkedin.com/posts/abc-activity-7330988768578920448-Je01'),
                    'iimjobs':dict(title='Healthcare Operations Head',url='https://www.iimjobs.com/j/ops-123456'),
                    'Indeed':dict(positionName='Healthcare Operations Manager',id='abc123456789'),
                    'India feed':dict(title='Hospital Operations Head',url='https://www.naukri.com/job-listings-ops-1234567890')}[name]
                return httpx.Response(200,json=[dict(sample,postedAt={'date':self.now.isoformat()} if name=='Hiring posts' else self.now.isoformat()),dict(sample,postedAt='7 days ago' if name=='Indeed' else boundary.isoformat()),dict(sample,postedAt=(boundary-timedelta(seconds=1)).isoformat())])
            with httpx.Client(base_url='https://api.apify.com/v2/',transport=httpx.MockTransport(reply)) as c:
                saved=[]
                rows=a.search(c,self.now,(name,actor,cents),saved.extend)
                self.assertEqual(len(rows),2,name)
                if days!=a.DAILY:
                    self.assertEqual(len(saved),2,name)
                self.assertEqual(len(a.collect(rows,self.now)[0]),1,name)

    def test_long_cycle(self):
        with a.client('') as c:
            info=a.account(c,self.now)
        start=self.now.timestamp()
        info.update(reset=start+31*86400,used=0)
        for day in range(31):
            for _ in range(5):
                a.reserve(info,start+day*86400)
        state=a.read(a.BASE/(info['owner']+'.json'))
        self.assertLessEqual(float(state['reserved']),3.75)
        self.assertEqual(state['spent']['LinkedIn jobs'],93)
        self.assertEqual(state['spent']['Hiring posts'],124)
        self.assertIsNone(a.reserve(dict(info,used=4),start+30*86400)[0])

    def test_links(self):
        urls=['https://in.indeed.com/viewjob?jk=123456789&from=feed',
              'https://www.naukri.com/job-listings-ops-1234567890',
              'https://www.iimjobs.com/j/operations-123456',
              'https://in.linkedin.com/jobs/view/ops-123456789',
              'https://jobs.lever.co/care/12345678',
              'https://jobs.lever.co/../12345678',
              'https://www.linkedin.com.example.com/jobs/view/1234567/']
        rows,targets=a.collect(self.rows+[dict(url=u,title='Healthcare Head India') for u in urls],self.now)
        self.assertEqual(len(rows),4)
        self.assertEqual(targets,{('Lever','care'):{'12345678'}})
        self.assertFalse(a.collect([dict(self.rows[0],title='Hospital Engineering')],self.now)[0])

    def test_direct_verification(self):
        raw=dict(id='12345678',text='Clinical Operations Head',categories=dict(location='Mumbai, India'),
                 descriptionPlain='Hospital operations',hostedUrl='https://jobs.lever.co/care/12345678')
        with patch.object(a.ds,'download',return_value=[raw,dict(raw,id='12345679')]):
            data=a.verify({('Lever','care'):{'12345678'}},self.now,{})
            self.assertEqual(len(data['apify:Lever:care']['jobs']),1)
        with patch.object(a.ds,'download',return_value=[]):
            self.assertEqual(a.verify({('Lever','care'):{'12345678'}},self.now,data)['apify:Lever:care']['jobs'],[])

    def test_local_connection(self):
        app=FastAPI()
        a.register(app,lambda r:nullcontext((None,None,None,self.pid)),Mock())
        body=dict(profile_key=self.pid.hex,token='fake-test-only-123456')
        with TestClient(app) as c:
            self.assertEqual(c.put('/apify',json=dict(body,profile_key=uuid4().hex)).status_code,409)
            r=c.put('/apify',json=body)
            self.assertEqual(r.status_code,200,r.text)
            self.assertNotIn(body['token'],r.text)
            self.assertNotIn(body['token'].encode(),(self.folder/'scheduled.private').read_bytes())
            a.tick(self.folder)
            a.tick(self.folder)
            self.assertEqual(len(self.posts),1)
            self.assertEqual(c.get('/apify').json()['reserved'],0.03)
            rows,_=read_alerts(a.ALERTS/self.pid.hex,{})
            self.assertTrue(rows[0]['via_apify'])
            self.assertEqual(c.put('/apify',json=dict(body,token='')).json()['connected'],False)
            self.assertFalse((self.folder/'scheduled.private').exists())
            self.assertTrue((a.ALERTS/self.pid.hex/'apify.json').exists())


    def test_desktop_to_inbox(self):
        from backend.northstar.apify_desktop import profiles,Connector
        from queue import Queue
        from types import SimpleNamespace
        folder=a.ALERTS/self.pid.hex
        folder.mkdir(parents=True)
        self.assertEqual(profiles(a),{self.pid.hex[-8:]:self.folder})
        ui=SimpleNamespace(folder=self.folder,search=a,results=Queue(),busy=False,
            profile=Mock(),key=Mock(),connect=Mock(),off=Mock(),status=Mock())
        def run(action,token=None):
            ui.busy=False
            Connector.run(ui,action,token)
            state,error=ui.results.get(timeout=8)
            self.assertIsNone(error)
            return state
        self.assertTrue(run('connect','test-only-apify-token')['connected'])
        self.assertEqual(len(self.posts),0)
        self.assertTrue(run('scan')['finished'])
        run('scan')
        self.assertEqual(len(self.posts),1)
        rows,skipped=read_alerts(folder,{})
        self.assertEqual((len(rows),skipped),(1,0))
        self.assertTrue(rows[0]['note'].startswith('Apify search result.'))
        self.assertEqual(rows[0]['source'],'LinkedIn Jobs')
        self.assertFalse(run('disconnect')['connected'])
        self.assertFalse((self.folder/'scheduled.private').exists())
        self.assertEqual(len(read_alerts(folder,{})[0]),1)
