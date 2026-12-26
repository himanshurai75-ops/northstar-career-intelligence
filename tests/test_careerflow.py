import unittest,json,httpx,time,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit
from backend.northstar import careerflow as cf
from backend.northstar.applications import identity

class Sync(unittest.TestCase):
    def setUp(self):
        self.d=dict(contacts=True,known={},linked={},uncertain={})
        self.url='https://example.org/role'
        self.row=dict(title='Manager',company='Clinic',url=self.url,stage='To Apply',contact='Test User',email='test@example.org',notes='Private',message='Private',resume='Private')
        self.jobs=[]
        self.contacts=[]
        self.calls=[]
    def call(self,tool,**args):
        if tool=='list_tracked_jobs': return dict(jobs=self.jobs.copy())
        if tool=='show_contacts': return dict(contacts=self.contacts.copy())
        self.calls.append((tool,args))
        return {}
    def run_sync(self,rev=1,closed=False):
        cf.reconcile(self.d,[(identity(self.url),rev,self.row,None,closed)],self.call,lambda:None)
    def test_dedupe(self):
        self.run_sync()
        self.assertEqual([t for t,a in self.calls],['save_job','add_contact'])
        self.assertNotIn('Private',str(self.calls))
        self.jobs=[dict(jobId='x',url=self.url,stage='Saved')]
        self.contacts=[dict(company='Clinic',name='Test User')]
        self.run_sync()
        self.assertEqual(len(self.calls),2)
        self.row['stage']='Applied'
        self.run_sync(2)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.d['stats']['review'],1)
    def test_exclusions(self):
        with patch.object(cf,'excluded_keys',return_value={identity(self.url)}):
            self.run_sync()
        self.assertEqual(self.calls,[])
        self.d['contacts']=False
        self.row['applied']='2026-12-23'
        self.run_sync()
        self.run_sync(closed=True)
        self.assertEqual(self.calls,[])
    def test_conflicts(self):
        self.jobs=[dict(jobId='x',url=self.url,stage='Interviewing')]
        self.d['contacts']=False
        self.run_sync()
        self.assertEqual(self.calls,[])
        self.assertEqual(self.d['stats']['review'],1)
    def test_ambiguous_write(self):
        self.d['contacts']=False
        def timeout(tool,**args):
            if tool=='save_job': raise TimeoutError()
            return self.call(tool,**args)
        with self.assertRaises(TimeoutError):
            cf.reconcile(self.d,[(identity(self.url),1,self.row,None,False)],timeout,lambda:None)
        self.run_sync()
        self.assertEqual(self.calls,[])
        self.assertEqual(self.d['stats']['review'],1)
    def test_protocol(self):
        def respond(req):
            if req.url.path.endswith('protected-resource'):return httpx.Response(200,json=dict(authorization_servers=[cf.HOST],resource=cf.MCP))
            if req.url.path.endswith('authorization-server'):return httpx.Response(200,json=dict(issuer=cf.HOST,registration_endpoint=cf.HOST+'/register',authorization_endpoint=cf.HOST+'/auth',token_endpoint=cf.HOST+'/token'))
            if req.url.path=='/register':return httpx.Response(201,json=dict(client_id='test'))
            if req.url.path=='/token':return httpx.Response(200,json=dict(access_token='test',refresh_token='rotated'))
            obj=json.loads(req.content)
            if 'id' not in obj:return httpx.Response(202)
            result={'protocolVersion':'2025-06-18'} if obj['method']=='initialize' else {'structuredContent':{'jobs':[]}}
            return httpx.Response(200,headers={'content-type':'text/event-stream'},text='data: '+json.dumps(dict(id=obj['id'],result=result))+'\n\n')
        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            link=cf.begin(client,['test'],SimpleNamespace(contacts=True,history=False))
            qs=parse_qs(urlsplit(link).query)
            self.assertEqual(qs['code_challenge_method'],['S256'])
            _,verifier,d=cf.PENDING.pop(qs['state'][0])
            self.assertNotIn(verifier,link)
            cf.token(client,d,grant_type='refresh_token',refresh_token='previous')
            self.assertEqual(d['refresh'],'rotated')
            call=cf.session(client,d)
            self.assertEqual(call('list_tracked_jobs'),{'jobs':[]})
            with self.assertRaises(cf.Failure): call('submit')
        with self.assertRaises(cf.Failure): cf.endpoint('https://other.example.org/')
    def test_encrypted_store(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'test.bin'
            cf.save(p,dict(access='test-value'))
            self.assertNotIn(b'test-value',p.read_bytes())
            self.assertEqual(cf.read(p)['access'],'test-value')
